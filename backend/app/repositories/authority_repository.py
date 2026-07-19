"""
Authority repository for database operations.

Features:
  - CRUD operations
  - Fuzzy search with pg_trgm (Tamil + English)
  - PostGIS spatial queries
  - District-wise filtering
  - Bulk import
  - Validation
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID
from sqlalchemy import select, func, or_, and_, insert, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.authority import Authority


class AuthorityRepository:
    """
    Authority repository for database operations.
    
    Database Optimizations:
      1. PostGIS GIST index on location column for fast spatial queries
      2. pg_trgm GIN indexes on name, name_tamil, address for fuzzy search
      3. Composite indexes on (state, district), (type, state), etc.
      4. Partial indexes for active authorities only
      5. Covering indexes for common queries
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, authority_data: Dict[str, Any]) -> Authority:
        """Create a new authority entry"""
        authority = Authority(**authority_data)
        self.session.add(authority)
        await self.session.flush()
        await self.session.refresh(authority)
        return authority
    
    async def get_by_id(self, authority_id: UUID) -> Optional[Authority]:
        """Get authority by ID"""
        result = await self.session.execute(
            select(Authority).where(Authority.id == authority_id)
        )
        return result.scalar_one_or_none()
    
    async def update(self, authority_id: UUID, authority_data: Dict[str, Any]) -> Optional[Authority]:
        """Update authority"""
        authority = await self.get_by_id(authority_id)
        if not authority:
            return None
        
        for key, value in authority_data.items():
            if hasattr(authority, key) and value is not None:
                setattr(authority, key, value)
        
        await self.session.flush()
        await self.session.refresh(authority)
        return authority
    
    async def delete(self, authority_id: UUID) -> bool:
        """Delete authority (soft delete by setting is_active=False)"""
        authority = await self.get_by_id(authority_id)
        if not authority:
            return False
        
        authority.is_active = False
        await self.session.flush()
        return True
    
    async def search(
        self,
        query: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        authority_type: Optional[str] = None,
        department: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        sort_by_distance: bool = False,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> Tuple[List[Authority], int]:
        """
        Search authorities with filters.
        
        Features:
          - Fuzzy search with pg_trgm (Tamil + English)
          - PostGIS distance sorting
          - Composite filters
          - Pagination
        """
        conditions = [Authority.is_active == True]
        
        # Fuzzy search
        if query:
            # Use trigram similarity for fuzzy search in both English and Tamil
            # The similarity threshold of 0.3 can be adjusted based on requirements
            conditions.append(
                or_(
                    func.similarity(Authority.name, query) > 0.3,
                    Authority.name.ilike(f"%{query}%"),
                    Authority.name_tamil.ilike(f"%{query}%"),
                    Authority.department.ilike(f"%{query}%"),
                    Authority.address.ilike(f"%{query}%"),
                    Authority.address_tamil.ilike(f"%{query}%"),
                )
            )
        
        # Filters
        if state:
            conditions.append(Authority.state.ilike(state))
        if district:
            conditions.append(Authority.district.ilike(district))
        if authority_type:
            conditions.append(Authority.type == authority_type)
        if department:
            conditions.append(Authority.department.ilike(department))
        
        # Build base query
        base_query = select(Authority)
        if conditions:
            base_query = base_query.where(and_(*conditions))
        
        # Get total count
        count_query = select(func.count()).select_from(Authority)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        total_result = await self.session.execute(count_query)
        total = total_result.scalar()
        
        # Build final query with ordering
        if sort_by_distance and latitude is not None and longitude is not None:
            # Sort by PostGIS distance
            query_obj = base_query.order_by(
                func.ST_Distance(
                    Authority.location,
                    func.ST_SetSRID(func.ST_MakePoint(longitude, latitude), 4326)
                )
            )
        else:
            # Default ordering: by name
            query_obj = base_query.order_by(Authority.name)
        
        # Pagination
        query_obj = query_obj.limit(limit).offset(offset)
        result = await self.session.execute(query_obj)
        authorities = result.scalars().all()
        
        return authorities, total
    
    async def get_by_state_district(
        self,
        state: str,
        district: str,
        authority_type: Optional[str] = None,
        department: Optional[str] = None,
    ) -> List[Authority]:
        """Get authorities by state and district with optional filters"""
        conditions = [
            Authority.state.ilike(state),
            Authority.district.ilike(district),
            Authority.is_active == True
        ]
        
        if authority_type:
            conditions.append(Authority.type == authority_type)
        if department:
            conditions.append(Authority.department.ilike(department))
        
        result = await self.session.execute(
            select(Authority)
            .where(and_(*conditions))
            .order_by(Authority.name)
        )
        return result.scalars().all()
    
    async def get_nearby(
        self,
        latitude: float,
        longitude: float,
        radius_km: float = 10,
        limit: int = 20,
        authority_type: Optional[str] = None,
    ) -> List[Authority]:
        """
        Get authorities near a location using PostGIS.
        
        Uses geography type for accurate distance calculation in meters.
        The GiST index on location column makes this query very fast.
        """
        # Build query with PostGIS
        query = text("""
            SELECT * FROM authorities
            WHERE 
                is_active = true
                AND ST_Distance(
                    location::geography,
                    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography
                ) <= :radius * 1000
                AND (:type IS NULL OR type = :type)
            ORDER BY ST_Distance(
                location::geography,
                ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography
            )
            LIMIT :limit
        """)
        
        result = await self.session.execute(
            query,
            {
                "latitude": latitude,
                "longitude": longitude,
                "radius": radius_km,
                "limit": limit,
                "type": authority_type,
            }
        )
        return result.scalars().all()
    
    async def bulk_import(
        self,
        authorities_data: List[Dict[str, Any]],
        skip_duplicates: bool = True,
        update_existing: bool = False,
    ) -> Dict[str, int]:
        """
        Bulk import authorities.
        
        Args:
            authorities_data: List of authority data
            skip_duplicates: Skip if authority with same name+district exists
            update_existing: Update if authority already exists
        
        Returns:
            Dict with counts: created, updated, skipped, errors
        """
        created = 0
        updated = 0
        skipped = 0
        errors = 0
        
        for auth_data in authorities_data:
            try:
                # Check if authority exists
                existing = await self.session.execute(
                    select(Authority).where(
                        and_(
                            Authority.name == auth_data.get("name"),
                            Authority.district == auth_data.get("district"),
                            Authority.state == auth_data.get("state"),
                        )
                    )
                )
                existing_auth = existing.scalar_one_or_none()
                
                if existing_auth:
                    if update_existing:
                        # Update existing
                        for key, value in auth_data.items():
                            if hasattr(existing_auth, key) and value is not None:
                                setattr(existing_auth, key, value)
                        updated += 1
                    else:
                        skipped += 1
                else:
                    # Create new
                    authority = Authority(**auth_data)
                    self.session.add(authority)
                    created += 1
            except Exception as e:
                errors += 1
                continue
        
        await self.session.commit()
        
        return {
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "errors": errors,
        }
    
    async def get_districts(self, state: str) -> List[str]:
        """Get all districts in a state"""
        result = await self.session.execute(
            select(Authority.district)
            .where(and_(Authority.state.ilike(state), Authority.is_active == True))
            .distinct()
            .order_by(Authority.district)
        )
        return [row[0] for row in result.all()]
    
    async def get_departments(self, state: Optional[str] = None) -> List[str]:
        """Get all departments, optionally filtered by state"""
        query = select(Authority.department).where(Authority.is_active == True)
        
        if state:
            query = query.where(Authority.state.ilike(state))
        
        query = query.distinct().order_by(Authority.department)
        result = await self.session.execute(query)
        return [row[0] for row in result.all() if row[0]]
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get authority statistics"""
        # Total authorities
        total_query = select(func.count()).select_from(Authority).where(Authority.is_active == True)
        total = (await self.session.execute(total_query)).scalar()
        
        # By state
        state_query = select(
            Authority.state,
            func.count().label('count')
        ).where(Authority.is_active == True).group_by(Authority.state).order_by(func.count().desc())
        state_result = await self.session.execute(state_query)
        by_state = {row.state: row.count for row in state_result.all()}
        
        # By type
        type_query = select(
            Authority.type,
            func.count().label('count')
        ).where(Authority.is_active == True).group_by(Authority.type).order_by(func.count().desc())
        type_result = await self.session.execute(type_query)
        by_type = {row.type: row.count for row in type_result.all()}
        
        # By department
        dept_query = select(
            Authority.department,
            func.count().label('count')
        ).where(and_(Authority.is_active == True, Authority.department.isnot(None))).group_by(Authority.department).order_by(func.count().desc())
        dept_result = await self.session.execute(dept_query)
        by_department = {row.department: row.count for row in dept_result.all()}
        
        return {
            "total": total or 0,
            "by_state": by_state,
            "by_type": by_type,
            "by_department": by_department,
        }
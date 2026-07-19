"""
Authority management router.

Features:
  - Admin CRUD operations
  - Fuzzy search (Tamil + English)
  - Nearest authority search with PostGIS
  - District-wise filtering
  - Bulk import
  - Statistics
"""

from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
import math

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.auth.dependencies import get_current_user, get_current_admin_user
from app.repositories.authority_repository import AuthorityRepository
from app.schemas.authority import (
    AuthorityCreate,
    AuthorityUpdate,
    AuthorityResponse,
    AuthoritySearchRequest,
    AuthoritySearchResponse,
    AuthorityBulkImportRequest,
    AuthorityBulkImportResponse,
    DistrictAuthoritiesResponse,
    AuthorityStatsResponse,
)
from app.database.database import get_session
from app.models.user import User

router = APIRouter(prefix="/authorities", tags=["authorities"])
logger = logging.getLogger(__name__)


# ── Public endpoints ─────────────────────────────────────────────────

@router.get("/search", response_model=AuthoritySearchResponse)
async def search_authorities(
    query: Optional[str] = Query(None, description="Search query (Tamil/English)"),
    state: Optional[str] = Query(None, description="State filter"),
    district: Optional[str] = Query(None, description="District filter"),
    authority_type: Optional[str] = Query(None, description="Authority type filter"),
    department: Optional[str] = Query(None, description="Department filter"),
    latitude: Optional[float] = Query(None, ge=-90, le=90, description="Latitude for nearby search"),
    longitude: Optional[float] = Query(None, ge=-180, le=180, description="Longitude for nearby search"),
    radius_km: float = Query(10, ge=1, le=100, description="Search radius in km"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    sort_by_distance: bool = Query(False, description="Sort by distance"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Search for government authorities.
    
    Features:
      - Fuzzy search with pg_trgm (Tamil + English)
      - PostGIS nearest authority search
      - District-wise filtering
      - Distance sorting
    """
    repo = AuthorityRepository(session)
    
    # If coordinates provided, use PostGIS nearest search
    if latitude is not None and longitude is not None:
        authorities = await repo.get_nearby(
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            limit=limit,
            authority_type=authority_type,
        )
        
        # Calculate distances
        for auth in authorities:
            auth.distance_km = calculate_distance(
                latitude, longitude,
                auth.latitude, auth.longitude
            )
        
        return AuthoritySearchResponse(
            authorities=[AuthorityResponse.model_validate(auth) for auth in authorities],
            total=len(authorities),
            limit=limit,
            offset=offset,
            query=query,
            filters={"state": state, "district": district, "radius_km": radius_km}
        )
    
    # Otherwise, use fuzzy text search
    authorities, total = await repo.search(
        query=query,
        state=state,
        district=district,
        authority_type=authority_type,
        department=department,
        limit=limit,
        offset=offset,
        sort_by_distance=sort_by_distance,
        latitude=latitude,
        longitude=longitude,
    )
    
    return AuthoritySearchResponse(
        authorities=[AuthorityResponse.model_validate(auth) for auth in authorities],
        total=total,
        limit=limit,
        offset=offset,
        query=query,
        filters={"state": state, "district": district, "authority_type": authority_type}
    )


@router.get("/{authority_id}", response_model=AuthorityResponse)
async def get_authority(
    authority_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get authority by ID"""
    try:
        auth_uuid = UUID(authority_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid authority ID format"
        )
    
    repo = AuthorityRepository(session)
    authority = await repo.get_by_id(auth_uuid)
    
    if not authority:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authority not found"
        )
    
    return AuthorityResponse.model_validate(authority)


@router.get("/state/{state}/district/{district}", response_model=DistrictAuthoritiesResponse)
async def get_authorities_by_location(
    state: str,
    district: str,
    authority_type: Optional[str] = Query(None, description="Filter by authority type"),
    department: Optional[str] = Query(None, description="Filter by department"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Get authorities by state and district.
    
    Returns district-wise breakdown with statistics.
    """
    repo = AuthorityRepository(session)
    authorities = await repo.get_by_state_district(
        state=state,
        district=district,
        authority_type=authority_type,
        department=department,
    )
    
    # Calculate statistics
    by_type = {}
    by_department = {}
    for auth in authorities:
        by_type[auth.type] = by_type.get(auth.type, 0) + 1
        if auth.department:
            by_department[auth.department] = by_department.get(auth.department, 0) + 1
    
    return DistrictAuthoritiesResponse(
        state=state,
        district=district,
        total_authorities=len(authorities),
        authorities=[AuthorityResponse.model_validate(auth) for auth in authorities],
        by_type=by_type,
        by_department=by_department,
    )


@router.get("/districts/{state}", response_model=List[str])
async def get_districts(
    state: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get all districts in a state"""
    repo = AuthorityRepository(session)
    districts = await repo.get_districts(state)
    return districts


@router.get("/departments", response_model=List[str])
async def get_departments(
    state: Optional[str] = Query(None, description="Filter by state"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get all departments, optionally filtered by state"""
    repo = AuthorityRepository(session)
    departments = await repo.get_departments(state)
    return departments


@router.get("/stats", response_model=AuthorityStatsResponse)
async def get_authority_stats(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get authority statistics"""
    repo = AuthorityRepository(session)
    stats = await repo.get_stats()
    return AuthorityStatsResponse(**stats)


# ── Admin endpoints ──────────────────────────────────────────────────

@router.post("/admin/seed", response_model=Dict[str, int])
async def seed_authorities(
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Seed database with sample authorities (admin only).
    
    Loads authorities from data/templates/authorities.json
    """
    import json
    from pathlib import Path
    
    repo = AuthorityRepository(session)
    
    # Load seed data
    seed_file = Path("data/templates/authorities.json")
    if not seed_file.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seed file not found"
        )
    
    with open(seed_file, "r", encoding="utf-8") as f:
        authorities_data = json.load(f)
    
    # Bulk import
    result = await repo.bulk_import(
        authorities_data=authorities_data,
        skip_duplicates=True,
        update_existing=False,
    )
    
    logger.info(f"Seeded authorities: {result}")
    return result


@router.post("/admin/bulk-import", response_model=AuthorityBulkImportResponse)
async def bulk_import_authorities(
    request: AuthorityBulkImportRequest,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Bulk import authorities (admin only).
    
    Features:
      - Skip duplicates
      - Update existing
      - Validation
    """
    repo = AuthorityRepository(session)
    
    # Convert Pydantic models to dicts
    authorities_data = [auth.model_dump() for auth in request.authorities]
    
    # Bulk import
    result = await repo.bulk_import(
        authorities_data=authorities_data,
        skip_duplicates=request.skip_duplicates,
        update_existing=request.update_existing,
    )
    
    return AuthorityBulkImportResponse(
        total=len(authorities_data),
        created=result["created"],
        updated=result["updated"],
        skipped=result["skipped"],
        errors=result["errors"],
    )


@router.post("/", response_model=AuthorityResponse)
async def create_authority(
    authority: AuthorityCreate,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Create new authority (admin only)"""
    repo = AuthorityRepository(session)
    
    # Create authority
    auth_data = authority.model_dump()
    new_auth = await repo.create(auth_data)
    
    logger.info(f"Created authority: {new_auth.id} - {new_auth.name}")
    return AuthorityResponse.model_validate(new_auth)


@router.put("/{authority_id}", response_model=AuthorityResponse)
async def update_authority(
    authority_id: str,
    authority: AuthorityUpdate,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Update authority (admin only)"""
    try:
        auth_uuid = UUID(authority_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid authority ID format"
        )
    
    repo = AuthorityRepository(session)
    
    # Update authority
    auth_data = authority.model_dump(exclude_unset=True)
    updated_auth = await repo.update(auth_uuid, auth_data)
    
    if not updated_auth:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authority not found"
        )
    
    logger.info(f"Updated authority: {updated_auth.id} - {updated_auth.name}")
    return AuthorityResponse.model_validate(updated_auth)


@router.delete("/{authority_id}")
async def delete_authority(
    authority_id: str,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete authority (soft delete, admin only)"""
    try:
        auth_uuid = UUID(authority_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid authority ID format"
        )
    
    repo = AuthorityRepository(session)
    deleted = await repo.delete(auth_uuid)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authority not found"
        )
    
    logger.info(f"Deleted authority: {auth_uuid}")
    return {"message": "Authority deleted successfully"}


# ── Helper functions ─────────────────────────────────────────────────

def calculate_distance(
    lat1: float, lon1: float,
    lat2: Optional[float], lon2: Optional[float]
) -> Optional[float]:
    """Calculate distance between two points in km (Haversine formula)"""
    if lat2 is None or lon2 is None:
        return None
    
    R = 6371  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = R * c
    return round(distance, 2)
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.complaint import Complaint, ComplaintTemplate, ComplaintStatus, ComplaintType
from app.repositories.base import BaseRepository

class ComplaintRepository(BaseRepository[Complaint]):
    """Repository for complaint operations"""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Complaint, session)
    
    async def get_user_complaints(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        status: Optional[ComplaintStatus] = None,
        complaint_type: Optional[ComplaintType] = None
    ) -> Tuple[List[Complaint], int]:
        """Get user's complaints with pagination and filtering"""
        query = select(Complaint).where(Complaint.user_id == user_id)
        
        if status:
            query = query.where(Complaint.status == status)
        if complaint_type:
            query = query.where(Complaint.complaint_type == complaint_type)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar()
        
        # Get paginated results
        query = query.order_by(Complaint.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(query)
        complaints = result.scalars().all()
        
        return list(complaints), total or 0
    
    async def get_complaint_by_id(self, complaint_id: UUID, user_id: UUID) -> Optional[Complaint]:
        """Get complaint by ID for a specific user"""
        query = select(Complaint).where(
            and_(Complaint.id == complaint_id, Complaint.user_id == user_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
    
    async def create_complaint(self, user_id: UUID, **kwargs) -> Complaint:
        """Create a new complaint"""
        complaint = Complaint(user_id=user_id, **kwargs)
        self.session.add(complaint)
        await self.session.flush()
        await self.session.refresh(complaint)
        return complaint
    
    async def update_complaint_status(
        self,
        complaint_id: UUID,
        status: ComplaintStatus,
        **kwargs
    ) -> Optional[Complaint]:
        """Update complaint status and other fields"""
        complaint = await self.get_by_id(complaint_id)
        if not complaint:
            return None
        
        complaint.status = status
        for key, value in kwargs.items():
            if hasattr(complaint, key) and value is not None:
                setattr(complaint, key, value)
        
        await self.session.flush()
        await self.session.refresh(complaint)
        return complaint
    
    async def get_active_templates(self, complaint_type: Optional[ComplaintType] = None) -> List[ComplaintTemplate]:
        """Get active complaint templates"""
        query = select(ComplaintTemplate).where(ComplaintTemplate.is_active == True)
        
        if complaint_type:
            query = query.where(ComplaintTemplate.complaint_type == complaint_type)
        
        query = query.order_by(ComplaintTemplate.name)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_template_by_id(self, template_id: UUID) -> Optional[ComplaintTemplate]:
        """Get template by ID"""
        return await self.get_by_id(template_id)
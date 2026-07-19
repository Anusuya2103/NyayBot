from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.feedback import Feedback, FeedbackType
from app.repositories.base import BaseRepository

class FeedbackRepository(BaseRepository[Feedback]):
    """Repository for feedback operations"""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Feedback, session)
    
    async def get_user_feedback(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        feedback_type: Optional[FeedbackType] = None,
        is_reviewed: Optional[bool] = None
    ) -> Tuple[List[Feedback], int]:
        """Get user's feedback with pagination and filtering"""
        query = select(Feedback).where(Feedback.user_id == user_id)
        
        if feedback_type:
            query = query.where(Feedback.feedback_type == feedback_type)
        if is_reviewed is not None:
            query = query.where(Feedback.is_reviewed == is_reviewed)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar()
        
        # Get paginated results
        query = query.order_by(Feedback.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(query)
        feedbacks = result.scalars().all()
        
        return list(feedbacks), total or 0
    
    async def get_feedback_by_message(self, message_id: UUID) -> List[Feedback]:
        """Get all feedback for a specific message"""
        query = select(Feedback).where(Feedback.message_id == message_id)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def create_feedback(self, user_id: UUID, **kwargs) -> Feedback:
        """Create new feedback"""
        feedback = Feedback(user_id=user_id, **kwargs)
        self.session.add(feedback)
        await self.session.flush()
        await self.session.refresh(feedback)
        return feedback
    
    async def get_unreviewed_feedback(self, limit: int = 100) -> List[Feedback]:
        """Get unreviewed feedback for admin"""
        query = select(Feedback).where(Feedback.is_reviewed == False).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_feedback_stats(self, user_id: Optional[UUID] = None) -> dict:
        """Get feedback statistics"""
        base_query = select(Feedback)
        if user_id:
            base_query = base_query.where(Feedback.user_id == user_id)
        
        # Count by type
        thumbs_up = len(await self.session.execute(
            select(Feedback).where(Feedback.feedback_type == FeedbackType.THUMBS_UP)
        ).scalars().all())
        
        thumbs_down = len(await self.session.execute(
            select(Feedback).where(Feedback.feedback_type == FeedbackType.THUMBS_DOWN)
        ).scalars().all())
        
        return {
            "thumbs_up": thumbs_up,
            "thumbs_down": thumbs_down,
            "total": thumbs_up + thumbs_down,
            "satisfaction_rate": (thumbs_up / (thumbs_up + thumbs_down) * 100) if (thumbs_up + thumbs_down) > 0 else 0
        }
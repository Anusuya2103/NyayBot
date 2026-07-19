from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import logging
import uuid

from app.auth.dependencies import get_current_user
from app.database.database import get_session
from app.models.user import User
from app.models.feedback import FeedbackType
from app.repositories.feedback_repository import FeedbackRepository
from app.schemas.feedback import (
    FeedbackCreate, FeedbackUpdate, FeedbackResponse,
    FeedbackListResponse
)

router = APIRouter(prefix="/feedback", tags=["feedback"])
logger = logging.getLogger(__name__)

@router.post("", response_model=FeedbackResponse)
async def create_feedback(
    feedback_data: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Create feedback for a message or session"""
    feedback_repo = FeedbackRepository(session)
    
    feedback = await feedback_repo.create_feedback(
        user_id=current_user.id,
        **feedback_data.dict()
    )
    
    return FeedbackResponse.model_validate(feedback)

@router.get("", response_model=FeedbackListResponse)
async def get_feedback(
    limit: int = 50,
    offset: int = 0,
    feedback_type: Optional[str] = None,
    is_reviewed: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's feedback"""
    feedback_repo = FeedbackRepository(session)
    
    # Convert string enum
    fb_type = FeedbackType(feedback_type) if feedback_type else None
    
    feedbacks, total = await feedback_repo.get_user_feedback(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        feedback_type=fb_type,
        is_reviewed=is_reviewed
    )
    
    return FeedbackListResponse(
        feedbacks=[FeedbackResponse.model_validate(f) for f in feedbacks],
        total=total,
        limit=limit,
        offset=offset
    )

@router.get("/message/{message_id}", response_model=List[FeedbackResponse])
async def get_feedback_by_message(
    message_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get all feedback for a specific message"""
    feedback_repo = FeedbackRepository(session)
    feedbacks = await feedback_repo.get_feedback_by_message(message_id)
    
    return [FeedbackResponse.model_validate(f) for f in feedbacks]

@router.put("/{feedback_id}", response_model=FeedbackResponse)
async def update_feedback(
    feedback_id: uuid.UUID,
    update_data: FeedbackUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Update feedback (admin only for review status)"""
    feedback_repo = FeedbackRepository(session)
    
    # Get feedback
    feedback = await feedback_repo.get_by_id(feedback_id)
    if not feedback or feedback.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback not found"
        )
    
    # Update fields
    if update_data.is_reviewed is not None:
        feedback.is_reviewed = update_data.is_reviewed
    if update_data.reviewed_by is not None:
        feedback.reviewed_by = update_data.reviewed_by
    if update_data.reviewed_at is not None:
        feedback.reviewed_at = update_data.reviewed_at
    
    await session.flush()
    await session.refresh(feedback)
    
    return FeedbackResponse.model_validate(feedback)

@router.delete("/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feedback(
    feedback_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete feedback"""
    feedback_repo = FeedbackRepository(session)
    feedback = await feedback_repo.get_by_id(feedback_id)
    
    if not feedback or feedback.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback not found"
        )
    
    await session.delete(feedback)
    await session.flush()

@router.get("/stats/summary")
async def get_feedback_stats(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get feedback statistics for current user"""
    feedback_repo = FeedbackRepository(session)
    stats = await feedback_repo.get_feedback_stats(user_id=current_user.id)
    
    return stats
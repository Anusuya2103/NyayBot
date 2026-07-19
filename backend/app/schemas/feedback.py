from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class FeedbackType(str):
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"
    REPORT = "report"
    SUGGESTION = "suggestion"

class FeedbackBase(BaseModel):
    """Base feedback schema"""
    feedback_type: str
    rating: Optional[int] = Field(None, ge=1, le=5)
    comment: Optional[str] = None
    reason: Optional[str] = None

class FeedbackCreate(FeedbackBase):
    """Schema for creating feedback"""
    message_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    user_input: Optional[str] = None
    ai_response: Optional[str] = None

class FeedbackUpdate(BaseModel):
    """Schema for updating feedback"""
    is_reviewed: Optional[bool] = None
    reviewed_by: Optional[UUID] = None
    reviewed_at: Optional[str] = None

class FeedbackResponse(FeedbackBase):
    """Schema for feedback response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: UUID
    message_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    user_input: Optional[str] = None
    ai_response: Optional[str] = None
    is_reviewed: bool = False
    reviewed_by: Optional[UUID] = None
    reviewed_at: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class FeedbackListResponse(BaseModel):
    """Schema for feedback list response"""
    feedbacks: List[FeedbackResponse]
    total: int
    limit: int
    offset: int
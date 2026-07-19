from sqlalchemy import Column, String, Text, JSON, ForeignKey, Enum, Integer, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class FeedbackType(str, enum.Enum):
    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"
    REPORT = "report"
    SUGGESTION = "suggestion"

class Feedback(BaseModel):
    """Feedback model for user feedback on AI responses"""
    __tablename__ = "feedback"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    message_id = Column(UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="CASCADE"), nullable=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=True)
    
    feedback_type = Column(Enum(FeedbackType), nullable=False)
    rating = Column(Integer, nullable=True)  # 1-5 rating
    
    # Content
    comment = Column(Text, nullable=True)
    reason = Column(String(255), nullable=True)  # Reason for negative feedback
    
    # Context
    user_input = Column(Text, nullable=True)  # The question asked
    ai_response = Column(Text, nullable=True)  # The response given
    
    # Metadata
    feedback_metadata = Column(JSON, default={})
    is_reviewed = Column(Boolean, default=False)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(String(50), nullable=True)
    
    # Relationships
    user = relationship("User", backref="feedback", foreign_keys=[user_id])
    message = relationship("ChatMessage", backref="feedback")
    
    __table_args__ = (
        Index("ix_feedback_user_type", "user_id", "feedback_type"),
        Index("ix_feedback_message", "message_id"),
        Index("ix_feedback_created_at", "created_at"),
        Index("ix_feedback_reviewed", "is_reviewed"),
    )
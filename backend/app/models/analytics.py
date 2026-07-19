from sqlalchemy import Column, String, Integer, Float, JSON, ForeignKey, Enum, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class EventType(str, enum.Enum):
    CHAT_MESSAGE = "chat_message"
    VOICE_INPUT = "voice_input"
    DOCUMENT_UPLOAD = "document_upload"
    DOCUMENT_VIEW = "document_view"
    COMPLAINT_CREATE = "complaint_create"
    COMPLAINT_EXPORT = "complaint_export"
    SEARCH = "search"
    LOGIN = "login"
    LOGOUT = "logout"
    SIGNUP = "signup"
    FEEDBACK = "feedback"
    BOOKMARK = "bookmark"
    ERROR = "error"

class Analytics(BaseModel):
    """Analytics model for tracking user interactions"""
    __tablename__ = "analytics"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    event_type = Column(Enum(EventType), nullable=False, index=True)
    
    # Event details
    event_data = Column(JSON, default={})
    
    # Context
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="SET NULL"), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(512), nullable=True)
    device_type = Column(String(50), nullable=True)  # mobile, desktop, tablet
    browser = Column(String(100), nullable=True)
    os = Column(String(100), nullable=True)
    
    # Performance metrics
    response_time_ms = Column(Integer, nullable=True)
    api_endpoint = Column(String(255), nullable=True)
    status_code = Column(Integer, nullable=True)
    
    # Relationships
    user = relationship("User", backref="analytics")
    
    __table_args__ = (
        Index("ix_analytics_user_event", "user_id", "event_type"),
        Index("ix_analytics_created_at", "created_at"),
        Index("ix_analytics_event_type", "event_type", "created_at"),
    )

class DailyStats(BaseModel):
    """Daily aggregated statistics"""
    __tablename__ = "daily_stats"
    
    date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    
    # User metrics
    total_users = Column(Integer, default=0)
    active_users = Column(Integer, default=0)
    new_users = Column(Integer, default=0)
    
    # Usage metrics
    total_messages = Column(Integer, default=0)
    total_voice_inputs = Column(Integer, default=0)
    total_documents_uploaded = Column(Integer, default=0)
    total_complaints_created = Column(Integer, default=0)
    total_searches = Column(Integer, default=0)
    
    # Performance metrics
    avg_response_time_ms = Column(Float, nullable=True)
    total_api_calls = Column(Integer, default=0)
    error_count = Column(Integer, default=0)
    
    # LLM metrics
    total_tokens_used = Column(Integer, default=0)
    avg_tokens_per_request = Column(Float, nullable=True)
    
    __table_args__ = (
        Index("ix_daily_stats_date", "date", unique=True),
    )

class LLMUsage(BaseModel):
    """Track LLM API usage and costs"""
    __tablename__ = "llm_usage"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="SET NULL"), nullable=True)
    
    # Request details
    model = Column(String(100), nullable=False)
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    
    # Cost tracking
    estimated_cost = Column(Float, nullable=True)
    currency = Column(String(10), default="USD")
    
    # Performance
    latency_ms = Column(Integer, nullable=True)
    status = Column(String(50), nullable=True)  # success, error, timeout
    
    # Context
    intent = Column(String(100), nullable=True)
    language = Column(String(10), nullable=True)
    
    __table_args__ = (
        Index("ix_llm_usage_user", "user_id", "created_at"),
        Index("ix_llm_usage_model", "model", "created_at"),
    )
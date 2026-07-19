from sqlalchemy import Column, String, Text, JSON, ForeignKey, Enum, Index, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class MessageRole(str, enum.Enum):
    USER = "USER"  # Changed to UPPERCASE to match what's being sent
    ASSISTANT = "ASSISTANT"
    SYSTEM = "SYSTEM"

class ChatSession(BaseModel):
    """Chat session model"""
    __tablename__ = "chat_sessions"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=True)
    language = Column(String(10), default="en", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    extra_data = Column(JSON, default={})
    
    # Relationships
    user = relationship("User", backref="chat_sessions")
    messages = relationship("ChatMessage", backref="chat_session", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("ix_chat_sessions_user_active", "user_id", "is_active"),
        Index("ix_chat_sessions_created_at", "created_at"),
    )

class ChatMessage(BaseModel):
    """Chat message model"""
    __tablename__ = "chat_messages"
    
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(Enum(MessageRole), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSON, default=[])
    extra_data = Column(JSON, default={})
    
    __table_args__ = (
        Index("ix_chat_messages_session_created", "session_id", "created_at"),
        Index("ix_chat_messages_role", "role"),
    )
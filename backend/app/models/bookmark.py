from sqlalchemy import Column, String, Text, JSON, ForeignKey, Enum, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class BookmarkType(str, enum.Enum):
    MESSAGE = "message"
    SESSION = "session"
    DOCUMENT = "document"
    COMPLAINT = "complaint"

class Bookmark(BaseModel):
    """Bookmark model for saved conversations and items"""
    __tablename__ = "bookmarks"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bookmark_type = Column(Enum(BookmarkType), nullable=False)
    
    # Referenced items
    message_id = Column(UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="CASCADE"), nullable=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True)
    complaint_id = Column(UUID(as_uuid=True), ForeignKey("complaints.id", ondelete="CASCADE"), nullable=True)
    
    # Content
    title = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    tags = Column(JSON, default=[])  # User-defined tags for organization
    
    # Metadata
    is_pinned = Column(Boolean, default=False)
    is_shared = Column(Boolean, default=False)
    bookmark_metadata = Column(JSON, default={})
    
    # Relationships
    user = relationship("User", backref="bookmarks")
    
    __table_args__ = (
        Index("ix_bookmarks_user_type", "user_id", "bookmark_type"),
        Index("ix_bookmarks_user_pinned", "user_id", "is_pinned"),
        Index("ix_bookmarks_created_at", "created_at"),
    )
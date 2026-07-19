from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class BookmarkType(str):
    MESSAGE = "message"
    SESSION = "session"
    DOCUMENT = "document"
    COMPLAINT = "complaint"

class BookmarkBase(BaseModel):
    """Base bookmark schema"""
    bookmark_type: str
    title: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None
    tags: List[str] = []
    is_pinned: bool = False

class BookmarkCreate(BookmarkBase):
    """Schema for creating a bookmark"""
    message_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    document_id: Optional[UUID] = None
    complaint_id: Optional[UUID] = None

class BookmarkUpdate(BaseModel):
    """Schema for updating a bookmark"""
    title: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    is_pinned: Optional[bool] = None
    is_shared: Optional[bool] = None

class BookmarkResponse(BookmarkBase):
    """Schema for bookmark response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: UUID
    message_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    document_id: Optional[UUID] = None
    complaint_id: Optional[UUID] = None
    is_shared: bool = False
    created_at: datetime
    updated_at: datetime

class BookmarkListResponse(BaseModel):
    """Schema for bookmark list response"""
    bookmarks: List[BookmarkResponse]
    total: int
    limit: int
    offset: int
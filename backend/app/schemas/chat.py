from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class Citation(BaseModel):
    source: str
    title: Optional[str] = None
    url: Optional[str] = None
    section: Optional[str] = None
    content: Optional[str] = None
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "source": "Consumer Protection Act, 2019",
                "section": "Section 2(1)(o)",
                "url": "https://consumer.gov.in/act"
            }
        }
    )

class ChatMessageRequest(BaseModel):
    """Request model for sending a chat message"""
    message: str = Field(..., description="User message", min_length=1)
    session_id: Optional[UUID] = Field(None, description="Existing session ID")
    language: str = Field("en", description="Language code (en/ta)")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "How do I file a consumer complaint?",
                "language": "en"
            }
        }
    )

class ChatMessageResponse(BaseModel):
    """Response model for a chat message"""
    id: UUID
    role: str
    content: str
    citations: List[Citation] = []
    created_at: datetime
    session_id: Optional[UUID] = None
    
    model_config = ConfigDict(from_attributes=True)

class ChatSessionResponse(BaseModel):
    """Response model for a chat session"""
    id: UUID
    title: str
    language: str
    messages: List[ChatMessageResponse] = []
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class ChatListResponse(BaseModel):
    """Response model for chat history list"""
    sessions: List[ChatSessionResponse]
    total: int
    limit: int
    offset: int
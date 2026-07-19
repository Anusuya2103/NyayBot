from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class DocumentType(str):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    IMAGE = "image"
    OTHER = "other"

class DocumentStatus(str):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class DocumentBase(BaseModel):
    """Base document schema"""
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    file_type: str
    doc_metadata: dict = {}

class DocumentCreate(DocumentBase):
    """Schema for creating a document"""
    pass

class DocumentUpdate(BaseModel):
    """Schema for updating a document"""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    doc_metadata: Optional[dict] = None

class DocumentResponse(DocumentBase):
    """Schema for document response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: UUID
    file_size: Optional[int] = None
    file_path: str
    file_url: Optional[str] = None
    status: str
    processing_error: Optional[str] = None
    content: Optional[str] = None
    summary: Optional[str] = None
    embedding_count: int = 0
    is_indexed: bool = False
    version: int = 1
    parent_document_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

class DocumentChunkResponse(BaseModel):
    """Schema for document chunk response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    document_id: UUID
    chunk_index: int
    content: str
    page_number: Optional[int] = None
    section: Optional[str] = None
    chunk_metadata: dict = {}
    token_count: Optional[int] = None
    created_at: datetime

class DocumentListResponse(BaseModel):
    """Schema for document list response"""
    documents: List[DocumentResponse]
    total: int
    limit: int
    offset: int

class DocumentUploadResponse(BaseModel):
    """Schema for document upload response"""
    id: UUID
    title: str
    file_type: str
    status: str
    message: str
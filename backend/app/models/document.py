from sqlalchemy import Column, String, Text, JSON, ForeignKey, Enum, Boolean, Integer, Float, Index
from sqlalchemy.dialects.postgresql import UUID, TSVECTOR
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class DocumentType(str, enum.Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    IMAGE = "image"
    OTHER = "other"

class DocumentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class Document(BaseModel):
    """Document model for uploaded legal documents"""
    __tablename__ = "documents"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    file_type = Column(Enum(DocumentType), nullable=False)
    file_size = Column(Integer, nullable=True)  # Size in bytes
    file_path = Column(String(512), nullable=False)
    file_url = Column(String(512), nullable=True)
    
    # Processing status
    status = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False)
    processing_error = Column(Text, nullable=True)
    
    # Content
    content = Column(Text, nullable=True)  # Extracted text content
    summary = Column(Text, nullable=True)
    doc_metadata = Column(JSON, default={})  # Additional metadata (author, date, pages, etc.)
    
    # Embeddings
    embedding_count = Column(Integer, default=0)  # Number of chunks embedded
    is_indexed = Column(Boolean, default=False)
    
    # Versioning
    version = Column(Integer, default=1)
    parent_document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=True)
    
    # Relationships
    user = relationship("User", backref="documents")
    chunks = relationship("DocumentChunk", backref="document", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("ix_documents_user_status", "user_id", "status"),
        Index("ix_documents_created_at", "created_at"),
        Index("ix_documents_file_type", "file_type"),
    )

class DocumentChunk(BaseModel):
    """Document chunk model for RAG"""
    __tablename__ = "document_chunks"
    
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)  # Order of chunk in document
    content = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=True)  # Store embedding as JSON array
    
    # Metadata
    page_number = Column(Integer, nullable=True)
    section = Column(String(255), nullable=True)
    chunk_metadata = Column(JSON, default={})
    
    # Search optimization
    token_count = Column(Integer, nullable=True)
    
    # Full-text search vector (PostgreSQL)
    search_vector = Column(TSVECTOR, nullable=True)
    
    __table_args__ = (
        Index("ix_document_chunks_document_index", "document_id", "chunk_index"),
        Index("ix_document_chunks_created_at", "created_at"),
        Index("ix_document_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )

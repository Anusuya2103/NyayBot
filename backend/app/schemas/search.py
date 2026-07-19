"""Pydantic schemas for semantic search API."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class SearchRequest(BaseModel):
    """Search request."""
    query: str = Field(..., description="Search query", min_length=1, max_length=1000)
    top_k: int = Field(5, description="Number of results to return", ge=1, le=20)
    filters: Optional[Dict[str, Any]] = Field(None, description="Metadata filters")
    use_cache: bool = Field(True, description="Whether to use cache")


class SearchResult(BaseModel):
    """Search result."""
    chunk_id: str
    document_id: str
    content: str
    score: float
    vector_score: float = 0.0
    keyword_score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    """Search response."""
    query: str
    results: List[SearchResult]
    total_results: int
    processing_time: float
    cache_hit: bool
    stats: Dict[str, Any]


class IndexDocumentRequest(BaseModel):
    """Request to index a document."""
    document_id: str = Field(..., description="Document ID to index")
    force_reindex: bool = Field(False, description="Force reindexing even if already indexed")


class IndexDocumentResponse(BaseModel):
    """Response from document indexing."""
    document_id: str
    status: str
    chunks_indexed: int
    processing_time: float


class DeleteDocumentRequest(BaseModel):
    """Request to delete a document."""
    document_id: str = Field(..., description="Document ID to delete")


class DeleteDocumentResponse(BaseModel):
    """Response from document deletion."""
    document_id: str
    status: str
    vectors_removed: int


class SearchHealthResponse(BaseModel):
    """Search service health."""
    status: str
    embedding_service: Dict[str, Any]
    vector_store: Dict[str, Any]
    cache_size: int
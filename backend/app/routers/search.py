"""Search API router for semantic document search."""

from __future__ import annotations

import logging
import time
from typing import Optional

import numpy as np

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth.dependencies import get_current_user
from app.models.user import User
from app.schemas.search import (
    SearchRequest,
    SearchResponse,
    SearchResult,
    IndexDocumentRequest,
    IndexDocumentResponse,
    DeleteDocumentRequest,
    DeleteDocumentResponse,
    SearchHealthResponse,
)
from app.services.search_service import HybridSearchService, SearchStats
from app.services.vector_store import FAISSVectorStore
from app.services.embeddings_service import EmbeddingService

router = APIRouter(prefix="/search", tags=["search"])
logger = logging.getLogger(__name__)


# ── Dependencies ─────────────────────────────────────────────────────

async def get_search_service(request) -> HybridSearchService:
    """Get search service from app state."""
    service = getattr(request.app.state, "search_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Search service not available",
        )
    return service


async def get_vector_store(request) -> FAISSVectorStore:
    """Get vector store from app state."""
    store = getattr(request.app.state, "vector_store", None)
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store not available",
        )
    return store


async def get_embedding_service(request) -> EmbeddingService:
    """Get embedding service from app state."""
    service = getattr(request.app.state, "embedding_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding service not available",
        )
    return service


# ── Search endpoints ─────────────────────────────────────────────────

@router.post("/", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    current_user: User = Depends(get_current_user),
    search_service: HybridSearchService = Depends(get_search_service),
):
    """
    Perform hybrid semantic + keyword search.
    
    Algorithm:
      1. Generate query embedding (Sentence Transformers)
      2. Search FAISS index (cosine similarity)
      3. Search PostgreSQL full-text search
      4. Merge results using Reciprocal Rank Fusion (RRF)
      5. Return top-K results
    
    Returns:
        - results: List of search results with scores
        - total_results: Total number of results
        - processing_time: Time taken in seconds
        - cache_hit: Whether result was cached
    """
    try:
        # Build filters
        filters = {
            "user_id": str(current_user.id),
        }
        if request.filters:
            filters.update(request.filters)
        
        # Perform search
        results, stats = await search_service.search(
            query=request.query,
            top_k=request.top_k,
            filters=filters,
            use_cache=request.use_cache,
        )
        
        # Convert to response format
        search_results = [
            SearchResult(
                chunk_id=r.chunk_id,
                document_id=r.document_id,
                content=r.content,
                score=r.score,
                vector_score=r.vector_score,
                keyword_score=r.keyword_score,
                metadata=r.metadata,
            )
            for r in results
        ]
        
        return SearchResponse(
            query=request.query,
            results=search_results,
            total_results=stats.total_results,
            processing_time=stats.processing_time,
            cache_hit=stats.cache_hit,
            stats={
                "vector_results": stats.vector_results,
                "keyword_results": stats.keyword_results,
                "combined_results": stats.combined_results,
            },
        )
    
    except Exception as e:
        logger.error(f"Search failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {str(e)}",
        )


@router.get("/health", response_model=SearchHealthResponse)
async def search_health(
    search_service: HybridSearchService = Depends(get_search_service),
):
    """Get search service health status."""
    try:
        health = await search_service.health_check()
        return SearchHealthResponse(
            status="healthy" if health.get("healthy") else "unhealthy",
            embedding_service=health.get("embeddings", {}),
            vector_store=health.get("vector_store", {}),
            cache_size=health.get("cache_size", 0),
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return SearchHealthResponse(
            status="unhealthy",
            embedding_service={"healthy": False, "error": str(e)},
            vector_store={"healthy": False, "error": str(e)},
            cache_size=0,
        )


# ── Document indexing endpoints ─────────────────────────────────────

@router.post("/index", response_model=IndexDocumentResponse)
async def index_document(
    request: IndexDocumentRequest,
    current_user: User = Depends(get_current_user),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
):
    """
    Index a document for semantic search.
    
    This endpoint:
      1. Retrieves document chunks from database
      2. Generates embeddings for each chunk
      3. Adds embeddings to FAISS index
      4. Updates document status to indexed
    """
    from app.database.database import get_session
    from app.repositories.document_repository import DocumentRepository
    from app.models.document import Document
    import uuid
    
    try:
        document_id = uuid.UUID(request.document_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document ID format",
        )
    
    async with get_session() as session:
        doc_repo = DocumentRepository(session)
        
        # Get document
        document = await doc_repo.get_by_id(document_id)
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )
        
        # Check ownership
        if document.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to index this document",
            )
        
        # Check if already indexed
        if document.is_indexed and not request.force_reindex:
            return IndexDocumentResponse(
                document_id=str(document.id),
                status="already_indexed",
                chunks_indexed=document.embedding_count,
                processing_time=0.0,
            )
        
        # Get chunks
        chunks = await doc_repo.get_document_chunks(document_id)
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Document has no chunks to index",
            )
        
        # Generate embeddings
        start_time = time.monotonic()
        texts = [chunk.content for chunk in chunks]
        embeddings = await embedding_service.embed_batch(texts)
        
        # Prepare data for vector store
        chunk_ids = [str(chunk.id) for chunk in chunks]
        metadata = [
            {
                "document_id": str(document.id),
                "chunk_id": str(chunk.id),
                "content": chunk.content,
                "chunk_index": chunk.chunk_index,
            }
            for chunk in chunks
        ]
        
        # Add to vector store
        valid_embeddings = [e for e in embeddings if e is not None]
        valid_indices = [i for i, e in enumerate(embeddings) if e is not None]
        
        if valid_embeddings:
            await vector_store.add_vectors(
                chunk_ids=[chunk_ids[i] for i in valid_indices],
                embeddings=np.array(valid_embeddings),
                metadata=[metadata[i] for i in valid_indices],
            )
        
        # Update document
        document.embedding_count = len(valid_embeddings)
        document.is_indexed = True
        await doc_repo.update_document_status(document_id, DocumentStatus.COMPLETED)
        
        processing_time = time.monotonic() - start_time
        
        return IndexDocumentResponse(
            document_id=str(document.id),
            status="indexed",
            chunks_indexed=len(valid_embeddings),
            processing_time=processing_time,
        )


@router.delete("/index", response_model=DeleteDocumentResponse)
async def delete_document_index(
    request: DeleteDocumentRequest,
    current_user: User = Depends(get_current_user),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
):
    """
    Remove a document from the search index.
    
    This endpoint:
      1. Removes vectors from FAISS index
      2. Updates document status
    """
    from app.database.database import get_session
    from app.repositories.document_repository import DocumentRepository
    import uuid
    
    try:
        document_id = uuid.UUID(request.document_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document ID format",
        )
    
    async with get_session() as session:
        doc_repo = DocumentRepository(session)
        
        # Get document
        document = await doc_repo.get_by_id(document_id)
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )
        
        # Check ownership
        if document.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to delete this document",
            )
        
        # Get chunk IDs
        chunks = await doc_repo.get_chunks_by_document_id(document_id)
        chunk_ids = [str(chunk.id) for chunk in chunks]
        
        # Remove from vector store
        vectors_removed = 0
        if chunk_ids:
            await vector_store.remove_vectors(chunk_ids)
            vectors_removed = len(chunk_ids)
        
        # Update document
        document.is_indexed = False
        document.embedding_count = 0
        await session.commit()
        
        return DeleteDocumentResponse(
            document_id=str(document.id),
            status="deleted",
            vectors_removed=vectors_removed,
        )


# ── Background indexing ─────────────────────────────────────────────

@router.post("/index/background")
async def start_background_indexing(
    current_user: User = Depends(get_current_user),
):
    """
    Start background indexing for all unindexed documents.
    
    This endpoint triggers a background task that:
      1. Finds all unindexed documents
      2. Generates embeddings
      3. Updates FAISS index
    """
    # TODO: Implement background task with Celery or asyncio.create_task
    return {
        "status": "started",
        "message": "Background indexing started (not yet implemented)",
    }
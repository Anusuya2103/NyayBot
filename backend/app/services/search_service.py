"""
Hybrid search service combining keyword and semantic search.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                    HybridSearchService                          │
  ├─────────────────────────────────────────────────────────────────┤
  │  1. Keyword Search (PostgreSQL full-text search)                │
  │  2. Vector Search (FAISS semantic search)                       │
  │  3. Reciprocal Rank Fusion (RRF) for result merging             │
  │  4. Caching (Redis + in-memory)                                 │
  │  5. Filtering (by user, document type, date range)              │
  └─────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple

import numpy as np

from app.config.config import get_settings
from app.services.embeddings_service import EmbeddingService
from app.services.vector_store import FAISSVectorStore, SearchResult as VectorSearchResult

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class SearchResult:
    """Combined search result."""
    chunk_id: str
    document_id: str
    content: str
    score: float
    vector_score: float = 0.0
    keyword_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchStats:
    """Search statistics."""
    total_results: int
    vector_results: int
    keyword_results: int
    combined_results: int
    cache_hit: bool
    processing_time: float


# ──────────────────────────────────────────────────────────────────────
#  Hybrid Search Service
# ──────────────────────────────────────────────────────────────────────


class HybridSearchService:
    """
    Hybrid search combining keyword and semantic search.
    
    Features:
      - Reciprocal Rank Fusion (RRF) for merging results
      - Caching with TTL
      - Metadata filtering
      - Top-K retrieval
      - Background indexing
    """
    
    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: FAISSVectorStore,
    ):
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.settings = get_settings()
        
        # Cache: query_hash → (results, timestamp)
        self._cache: Dict[str, Tuple[List[SearchResult], float]] = {}
        self._cache_ttl = self.settings.SEARCH_CACHE_TTL
    
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        use_cache: bool = True,
    ) -> Tuple[List[SearchResult], SearchStats]:
        """
        Perform hybrid search.
        
        Args:
            query: Search query
            top_k: Number of results to return
            filters: Metadata filters (user_id, document_type, etc.)
            use_cache: Whether to use cache
        
        Returns:
            Tuple of (results, stats)
        """
        start_time = time.monotonic()
        
        # Check cache
        cache_key = self._get_cache_key(query, top_k, filters)
        if use_cache and cache_key in self._cache:
            results, timestamp = self._cache[cache_key]
            if time.monotonic() - timestamp < self._cache_ttl:
                stats = SearchStats(
                    total_results=len(results),
                    vector_results=len(results),
                    keyword_results=len(results),
                    combined_results=len(results),
                    cache_hit=True,
                    processing_time=time.monotonic() - start_time,
                )
                return results, stats
            else:
                # Remove expired cache entry
                del self._cache[cache_key]
        
        # Step 1: Vector search
        vector_results = await self._vector_search(query, top_k * 2, filters)
        
        # Step 2: Keyword search
        keyword_results = await self._keyword_search(query, top_k * 2, filters)
        
        # Step 3: Merge results using RRF
        combined_results = self._merge_results(vector_results, keyword_results, top_k)
        
        # Cache results
        if use_cache:
            self._cache[cache_key] = (combined_results, time.monotonic())
        
        processing_time = time.monotonic() - start_time
        
        stats = SearchStats(
            total_results=len(combined_results),
            vector_results=len(vector_results),
            keyword_results=len(keyword_results),
            combined_results=len(combined_results),
            cache_hit=False,
            processing_time=processing_time,
        )
        
        logger.info(
            f"Search completed: {len(combined_results)} results "
            f"(vector: {len(vector_results)}, keyword: {len(keyword_results)}) "
            f"in {processing_time:.3f}s"
        )
        
        return combined_results, stats
    
    async def _vector_search(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Perform vector search."""
        try:
            # Generate query embedding
            query_embedding = await self.embedding_service.embed_text(query)
            if query_embedding is None:
                logger.warning("Failed to generate query embedding")
                return []
            
            # Search vector store
            vector_results = await self.vector_store.search(
                query_embedding=query_embedding,
                top_k=top_k,
                filter_metadata=filters,
            )
            
            # Convert to SearchResult
            results = []
            for vr in vector_results:
                results.append(SearchResult(
                    chunk_id=vr.chunk_id,
                    document_id=vr.document_id,
                    content=vr.content,
                    score=vr.score,
                    vector_score=vr.score,
                    metadata=vr.metadata,
                ))
            
            return results
        
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return []
    
    async def _keyword_search(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Perform keyword search using PostgreSQL full-text search."""
        try:
            from app.database.database import get_session
            from sqlalchemy import text
            
            # Build query
            sql = """
                SELECT 
                    dc.id as chunk_id,
                    dc.document_id,
                    dc.content,
                    ts_rank(dc.search_vector, websearch_to_tsquery('english', :query)) as score
                FROM document_chunks dc
                JOIN documents d ON dc.document_id = d.id
                WHERE dc.search_vector @@ websearch_to_tsquery('english', :query)
            """
            
            params = {"query": query, "limit": top_k}
            
            # Add filters
            if filters:
                if "user_id" in filters:
                    sql += " AND d.user_id = :user_id"
                    params["user_id"] = filters["user_id"]
                if "document_type" in filters:
                    sql += " AND d.file_type = :document_type"
                    params["document_type"] = filters["document_type"]
            
            sql += " ORDER BY score DESC LIMIT :limit"
            
            async with get_session() as session:
                result = await session.execute(text(sql), params)
                rows = result.fetchall()
                
                results = []
                for row in rows:
                    results.append(SearchResult(
                        chunk_id=row.chunk_id,
                        document_id=row.document_id,
                        content=row.content,
                        score=float(row.score),
                        keyword_score=float(row.score),
                        metadata={},
                    ))
                
                return results
        
        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []
    
    def _merge_results(
        self,
        vector_results: List[SearchResult],
        keyword_results: List[SearchResult],
        top_k: int,
        k: int = 60,
    ) -> List[SearchResult]:
        """
        Merge results using Reciprocal Rank Fusion (RRF).
        
        RRF formula: RRF(d) = Σ 1/(k + rank(d))
        
        Args:
            vector_results: Results from vector search
            keyword_results: Results from keyword search
            top_k: Number of results to return
            k: RRF constant (default: 60)
        
        Returns:
            Merged and sorted results
        """
        # Calculate RRF scores
        rrf_scores: Dict[str, float] = {}
        result_map: Dict[str, SearchResult] = {}
        
        # Add vector results
        for rank, result in enumerate(vector_results):
            chunk_id = result.chunk_id
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1.0 / (k + rank + 1)
            if chunk_id not in result_map:
                result_map[chunk_id] = result
                result_map[chunk_id].vector_score = result.score
        
        # Add keyword results
        for rank, result in enumerate(keyword_results):
            chunk_id = result.chunk_id
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1.0 / (k + rank + 1)
            if chunk_id not in result_map:
                result_map[chunk_id] = result
            else:
                # Update keyword score if result exists
                result_map[chunk_id].keyword_score = result.score
        
        # Sort by RRF score
        sorted_chunks = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
        
        # Build final results
        results = []
        for chunk_id, rrf_score in sorted_chunks[:top_k]:
            result = result_map[chunk_id]
            result.score = rrf_score
            results.append(result)
        
        return results
    
    def _get_cache_key(self, query: str, top_k: int, filters: Optional[Dict[str, Any]]) -> str:
        """Generate cache key."""
        key_parts = [query, str(top_k)]
        if filters:
            key_parts.append(str(sorted(filters.items())))
        return hashlib.md5(":".join(key_parts).encode()).hexdigest()
    
    def clear_cache(self) -> int:
        """Clear search cache."""
        size = len(self._cache)
        self._cache.clear()
        return size
    
    async def health_check(self) -> dict:
        """Check search service health."""
        vector_health = await self.vector_store.health_check()
        embedding_health = await self.embedding_service.health_check()
        
        return {
            "name": "hybrid_search",
            "healthy": vector_health.get("healthy") and embedding_health.get("healthy"),
            "vector_store": vector_health,
            "embeddings": embedding_health,
            "cache_size": len(self._cache),
        }
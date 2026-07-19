"""
FAISS vector store for semantic document search.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                    FAISSVectorStore                             │
  ├─────────────────────────────────────────────────────────────────┤
  │  Index: IndexFlatIP (inner product) or IndexFlatL2 (L2)        │
  │  Metadata: PostgreSQL (document_id, chunk_id, page, section)   │
  │  Incremental: Add/remove vectors without full rebuild           │
  │  Persistence: Save/load index to disk                          │
  └─────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import asyncio
import logging
import pickle
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

import numpy as np

from app.config.config import get_settings

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class SearchResult:
    """Result from vector search."""
    chunk_id: str
    document_id: str
    content: str
    score: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class IndexStats:
    """Vector index statistics."""
    total_vectors: int
    dimension: int
    index_type: str
    last_updated: float
    document_count: int


# ──────────────────────────────────────────────────────────────────────
#  FAISS Vector Store
# ──────────────────────────────────────────────────────────────────────


class FAISSVectorStore:
    """
    FAISS-based vector store for semantic search.
    
    Features:
      - Incremental add/remove (no full rebuild)
      - Persistence to disk
      - Metadata filtering
      - Top-K retrieval with similarity scores
      - Batch operations
    """
    
    def __init__(self, index_path: Optional[str] = None):
        self.settings = get_settings()
        self.index_path = index_path or self.settings.VECTOR_INDEX_PATH
        self.dimension = self.settings.EMBEDDING_DIMENSION
        
        self._index = None
        self._metadata: List[Dict[str, Any]] = []  # Parallel to vectors
        self._id_to_index: Dict[str, int] = {}  # chunk_id → index position
        self._index_to_id: Dict[int, str] = {}  # index position → chunk_id
        self._lock = asyncio.Lock()
        
        # Ensure directory exists
        Path(self.index_path).parent.mkdir(parents=True, exist_ok=True)
    
    async def initialize(self) -> None:
        """Initialize or load existing index."""
        async with self._lock:
            try:
                import faiss
                
                # Try to load existing index
                index_file = Path(self.index_path)
                metadata_file = Path(f"{self.index_path}.metadata.pkl")
                
                if index_file.exists() and metadata_file.exists():
                    logger.info(f"Loading existing FAISS index from {self.index_path}")
                    
                    # Load index
                    loop = asyncio.get_event_loop()
                    self._index = await loop.run_in_executor(
                        None,
                        faiss.read_index,
                        str(index_file)
                    )
                    
                    # Load metadata
                    with open(metadata_file, "rb") as f:
                        data = pickle.load(f)
                        self._metadata = data["metadata"]
                        self._id_to_index = data["id_to_index"]
                        self._index_to_id = data["index_to_id"]
                    
                    logger.info(f"Loaded index with {self._index.ntotal} vectors")
                else:
                    # Create new index
                    logger.info(f"Creating new FAISS index (dimension={self.dimension})")
                    
                    # Use IndexFlatIP for cosine similarity (requires normalized vectors)
                    # Use IndexFlatL2 for Euclidean distance
                    self._index = faiss.IndexFlatIP(self.dimension)
                    self._metadata = []
                    self._id_to_index = {}
                    self._index_to_id = {}
                    
                    logger.info("New FAISS index created")
                
            except Exception as e:
                logger.error(f"Failed to initialize FAISS index: {e}")
                raise
    
    async def add_vectors(
        self,
        chunk_ids: List[str],
        embeddings: np.ndarray,
        metadata: List[Dict[str, Any]],
    ) -> None:
        """
        Add vectors to the index (incremental).
        
        Args:
            chunk_ids: Unique chunk identifiers
            embeddings: Embedding vectors (normalized)
            metadata: Metadata for each chunk
        """
        if len(chunk_ids) != len(embeddings):
            raise ValueError("chunk_ids and embeddings must have same length")
        
        async with self._lock:
            try:
                import faiss
                
                # Ensure embeddings are numpy arrays
                embeddings = np.array(embeddings, dtype=np.float32)
                
                # Normalize if using inner product (cosine similarity)
                if isinstance(self._index, faiss.IndexFlatIP):
                    faiss.normalize_L2(embeddings)
                
                # Get current size
                current_size = self._index.ntotal
                
                # Add vectors to index
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None,
                    self._index.add,
                    embeddings
                )
                
                # Update metadata and mappings
                for i, (chunk_id, meta) in enumerate(zip(chunk_ids, metadata)):
                    idx = current_size + i
                    self._id_to_index[chunk_id] = idx
                    self._index_to_id[idx] = chunk_id
                    self._metadata.append(meta)
                
                logger.info(f"Added {len(chunk_ids)} vectors to index (total: {self._index.ntotal})")
                
                # Persist to disk
                await self._save()
                
            except Exception as e:
                logger.error(f"Failed to add vectors: {e}")
                raise
    
    async def remove_vectors(self, chunk_ids: List[str]) -> None:
        """
        Remove vectors from the index.
        
        Note: FAISS doesn't support efficient removal, so we rebuild the index.
        For large-scale deletions, consider using a deletion marker approach.
        """
        if not chunk_ids:
            return
        
        async with self._lock:
            try:
                import faiss
                
                # Get indices to remove
                indices_to_remove = set()
                for chunk_id in chunk_ids:
                    if chunk_id in self._id_to_index:
                        indices_to_remove.add(self._id_to_index[chunk_id])
                
                if not indices_to_remove:
                    logger.warning(f"No vectors found for chunk_ids: {chunk_ids}")
                    return
                
                # Create new index with remaining vectors
                remaining_indices = [
                    i for i in range(self._index.ntotal)
                    if i not in indices_to_remove
                ]
                
                if not remaining_indices:
                    # All vectors removed, create empty index
                    self._index = faiss.IndexFlatIP(self.dimension)
                    self._metadata = []
                    self._id_to_index = {}
                    self._index_to_id = {}
                else:
                    # Extract remaining vectors
                    loop = asyncio.get_event_loop()
                    remaining_vectors = np.zeros(
                        (len(remaining_indices), self.dimension),
                        dtype=np.float32
                    )
                    
                    for new_idx, old_idx in enumerate(remaining_indices):
                        # FAISS doesn't have direct vector extraction, so we reconstruct
                        # For IndexFlat, we can use reconstruct
                        self._index.reconstruct(old_idx, remaining_vectors[new_idx])
                    
                    # Create new index
                    new_index = faiss.IndexFlatIP(self.dimension)
                    new_index.add(remaining_vectors)
                    
                    # Update metadata and mappings
                    new_metadata = []
                    new_id_to_index = {}
                    new_index_to_id = {}
                    
                    for new_idx, old_idx in enumerate(remaining_indices):
                        chunk_id = self._index_to_id[old_idx]
                        new_id_to_index[chunk_id] = new_idx
                        new_index_to_id[new_idx] = chunk_id
                        new_metadata.append(self._metadata[old_idx])
                    
                    # Replace old index
                    self._index = new_index
                    self._metadata = new_metadata
                    self._id_to_index = new_id_to_index
                    self._index_to_id = new_index_to_id
                
                logger.info(f"Removed {len(indices_to_remove)} vectors (total: {self._index.ntotal})")
                
                # Persist to disk
                await self._save()
                
            except Exception as e:
                logger.error(f"Failed to remove vectors: {e}")
                raise
    
    async def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """
        Search for similar vectors.
        
        Args:
            query_embedding: Query vector (normalized)
            top_k: Number of results to return
            filter_metadata: Optional metadata filters
        
        Returns:
            List of SearchResult sorted by similarity (descending)
        """
        async with self._lock:
            try:
                if self._index.ntotal == 0:
                    return []
                
                # Ensure query is numpy array
                query_embedding = np.array([query_embedding], dtype=np.float32)
                
                # Normalize if using inner product
                import faiss
                if isinstance(self._index, faiss.IndexFlatIP):
                    faiss.normalize_L2(query_embedding)
                
                # Search
                loop = asyncio.get_event_loop()
                scores, indices = await loop.run_in_executor(
                    None,
                    self._index.search,
                    query_embedding,
                    top_k
                )
                
                # Build results
                results = []
                for score, idx in zip(scores[0], indices[0]):
                    if idx == -1:  # FAISS returns -1 for empty slots
                        break
                    
                    chunk_id = self._index_to_id.get(idx)
                    if not chunk_id:
                        continue
                    
                    metadata = self._metadata[idx]
                    
                    # Apply metadata filters
                    if filter_metadata:
                        match = True
                        for key, value in filter_metadata.items():
                            if metadata.get(key) != value:
                                match = False
                                break
                        if not match:
                            continue
                    
                    results.append(SearchResult(
                        chunk_id=chunk_id,
                        document_id=metadata.get("document_id", ""),
                        content=metadata.get("content", ""),
                        score=float(score),
                        metadata=metadata,
                    ))
                
                return results
                
            except Exception as e:
                logger.error(f"Search failed: {e}")
                return []
    
    async def get_stats(self) -> IndexStats:
        """Get index statistics."""
        async with self._lock:
            # Count unique documents
            document_ids = set()
            for meta in self._metadata:
                doc_id = meta.get("document_id")
                if doc_id:
                    document_ids.add(doc_id)
            
            import faiss
            index_type = "IndexFlatIP" if isinstance(self._index, faiss.IndexFlatIP) else "IndexFlatL2"
            
            return IndexStats(
                total_vectors=self._index.ntotal if self._index else 0,
                dimension=self.dimension,
                index_type=index_type,
                last_updated=time.time(),
                document_count=len(document_ids),
            )
    
    async def _save(self) -> None:
        """Persist index and metadata to disk."""
        try:
            loop = asyncio.get_event_loop()
            
            # Save index
            index_file = str(self.index_path)
            await loop.run_in_executor(
                None,
                self._index.write,
                index_file
            )
            
            # Save metadata
            metadata_file = f"{self.index_path}.metadata.pkl"
            with open(metadata_file, "wb") as f:
                pickle.dump({
                    "metadata": self._metadata,
                    "id_to_index": self._id_to_index,
                    "index_to_id": self._index_to_id,
                }, f)
            
            logger.debug(f"Index saved to {self.index_path}")
            
        except Exception as e:
            logger.error(f"Failed to save index: {e}")
    
    async def clear(self) -> None:
        """Clear all vectors from the index."""
        async with self._lock:
            try:
                import faiss
                
                self._index = faiss.IndexFlatIP(self.dimension)
                self._metadata = []
                self._id_to_index = {}
                self._index_to_id = {}
                
                await self._save()
                logger.info("Index cleared")
                
            except Exception as e:
                logger.error(f"Failed to clear index: {e}")
                raise
    
    async def health_check(self) -> dict:
        """Check vector store health."""
        try:
            stats = await self.get_stats()
            return {
                "name": "faiss",
                "healthy": True,
                "total_vectors": stats.total_vectors,
                "dimension": stats.dimension,
                "index_type": stats.index_type,
            }
        except Exception as e:
            return {"name": "faiss", "healthy": False, "error": str(e)}
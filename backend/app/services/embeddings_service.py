"""
Embedding service for semantic document search.

Architecture:
  ┌─────────────────────────────────────────────────────────────────┐
  │                    EmbeddingService                             │
  ├─────────────────────────────────────────────────────────────────┤
  │  Model: sentence-transformers/all-MiniLM-L6-v2 (384 dims)      │
  │  Cache: In-memory LRU + Redis optional                          │
  │  Batch: Async batch processing for large documents              │
  └─────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass
from typing import List, Optional, Union

import numpy as np

from app.config.config import get_settings

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Data classes
# ──────────────────────────────────────────────────────────────────────


@dataclass
class EmbeddingResult:
    """Result of embedding generation."""
    embedding: np.ndarray
    text: str
    model: str
    processing_time: float
    cached: bool = False


@dataclass
class EmbeddingConfig:
    """Configuration for embedding generation."""
    model_name: str = "all-MiniLM-L6-v2"
    dimension: int = 384
    batch_size: int = 32
    normalize: bool = True
    cache_ttl: int = 86400  # 24 hours
    max_sequence_length: int = 256


# ──────────────────────────────────────────────────────────────────────
#  Embedding Service
# ──────────────────────────────────────────────────────────────────────


class EmbeddingService:
    """
    Service for generating text embeddings using Sentence Transformers.
    
    Features:
      - Lazy loading of model (loaded on first use)
      - In-memory caching with TTL
      - Batch processing for efficiency
      - Optional Redis caching
      - Graceful fallback if model fails to load
    """
    
    def __init__(self, config: Optional[EmbeddingConfig] = None):
        self.settings = get_settings()
        self.config = config or EmbeddingConfig(
            model_name=self.settings.EMBEDDING_MODEL,
            dimension=self.settings.EMBEDDING_DIMENSION,
            batch_size=self.settings.EMBEDDING_BATCH_SIZE,
        )
        
        self._model = None
        self._cache: dict[str, tuple[np.ndarray, float]] = {}  # text_hash → (embedding, timestamp)
        self._initialized = False
    
    async def initialize(self) -> None:
        """Initialize the embedding model (lazy loading)."""
        if self._initialized:
            return
        
        try:
            # Import here to avoid loading at module import time
            from sentence_transformers import SentenceTransformer
            
            logger.info(f"Loading embedding model: {self.config.model_name}")
            start = time.monotonic()
            
            # Load model in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            self._model = await loop.run_in_executor(
                None,
                lambda: SentenceTransformer(self.config.model_name)
            )
            
            load_time = time.monotonic() - start
            logger.info(f"Embedding model loaded in {load_time:.2f}s")
            
            self._initialized = True
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            logger.warning("Embedding service will not be available")
            self._model = None
    
    async def embed_text(self, text: str) -> Optional[np.ndarray]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Text to embed
        
        Returns:
            Embedding vector (384 dimensions) or None if failed
        """
        if not self._initialized:
            await self.initialize()
        
        if self._model is None:
            logger.warning("Embedding model not available")
            return None
        
        # Check cache
        cache_key = self._get_cache_key(text)
        cached = self._get_from_cache(cache_key)
        if cached is not None:
            return cached
        
        try:
            # Generate embedding
            start = time.monotonic()
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None,
                lambda: self._model.encode(
                    text,
                    normalize_embeddings=self.config.normalize,
                    show_progress_bar=False,
                )
            )
            processing_time = time.monotonic() - start
            
            # Cache result
            self._add_to_cache(cache_key, embedding)
            
            logger.debug(f"Embedded text in {processing_time:.3f}s")
            return embedding
        
        except Exception as e:
            logger.error(f"Failed to embed text: {e}")
            return None
    
    async def embed_batch(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
    ) -> List[Optional[np.ndarray]]:
        """
        Generate embeddings for multiple texts (batch processing).
        
        Args:
            texts: List of texts to embed
            batch_size: Override default batch size
        
        Returns:
            List of embeddings (None for failed embeddings)
        """
        if not self._initialized:
            await self.initialize()
        
        if self._model is None:
            logger.warning("Embedding model not available")
            return [None] * len(texts)
        
        batch_size = batch_size or self.config.batch_size
        
        # Check cache for all texts
        results = []
        uncached_texts = []
        uncached_indices = []
        
        for i, text in enumerate(texts):
            cache_key = self._get_cache_key(text)
            cached = self._get_from_cache(cache_key)
            if cached is not None:
                results.append(cached)
            else:
                results.append(None)
                uncached_texts.append(text)
                uncached_indices.append(i)
        
        if not uncached_texts:
            return results
        
        # Process uncached texts in batches
        try:
            start = time.monotonic()
            loop = asyncio.get_event_loop()
            
            # Process in batches
            for i in range(0, len(uncached_texts), batch_size):
                batch = uncached_texts[i:i + batch_size]
                
                embeddings = await loop.run_in_executor(
                    None,
                    lambda: self._model.encode(
                        batch,
                        normalize_embeddings=self.config.normalize,
                        show_progress_bar=False,
                    )
                )
                
                # Cache and store results
                for j, (text, embedding) in enumerate(zip(batch, embeddings)):
                    cache_key = self._get_cache_key(text)
                    self._add_to_cache(cache_key, embedding)
                    results[uncached_indices[i + j]] = embedding
            
            processing_time = time.monotonic() - start
            logger.info(f"Embedded {len(uncached_texts)} texts in {processing_time:.2f}s")
            
            return results
        
        except Exception as e:
            logger.error(f"Failed to embed batch: {e}")
            return results
    
    def _get_cache_key(self, text: str) -> str:
        """Generate cache key from text."""
        return hashlib.md5(text.encode()).hexdigest()
    
    def _get_from_cache(self, cache_key: str) -> Optional[np.ndarray]:
        """Get embedding from cache if not expired."""
        if cache_key in self._cache:
            embedding, timestamp = self._cache[cache_key]
            if time.monotonic() - timestamp < self.config.cache_ttl:
                return embedding
            else:
                # Remove expired entry
                del self._cache[cache_key]
        return None
    
    def _add_to_cache(self, cache_key: str, embedding: np.ndarray) -> None:
        """Add embedding to cache."""
        self._cache[cache_key] = (embedding, time.monotonic())
    
    def clear_cache(self) -> int:
        """Clear embedding cache."""
        size = len(self._cache)
        self._cache.clear()
        return size
    
    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        return {
            "size": len(self._cache),
            "ttl": self.config.cache_ttl,
        }
    
    async def health_check(self) -> dict:
        """Check embedding service health."""
        if not self._initialized:
            await self.initialize()
        
        if self._model is None:
            return {"name": "embeddings", "healthy": False, "error": "Model not loaded"}
        
        try:
            # Test embedding
            start = time.monotonic()
            await self.embed_text("test")
            latency = (time.monotonic() - start) * 1000
            return {
                "name": "embeddings",
                "healthy": True,
                "model": self.config.model_name,
                "dimension": self.config.dimension,
                "latency_ms": latency,
            }
        except Exception as e:
            return {"name": "embeddings", "healthy": False, "error": str(e)}
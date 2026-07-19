from typing import Optional, Any, Dict
import json
import hashlib
import redis.asyncio as redis
from datetime import datetime, timezone, timedelta
import logging

from app.config.config import get_settings

logger = logging.getLogger(__name__)

class CacheService:
    """Redis cache service for the application"""
    
    def __init__(self):
        self.settings = get_settings()
        self.redis_client = None
        self.default_ttl = 3600  # 1 hour
        self._connected = False
    
    async def connect(self):
        """Connect to Redis"""
        if not self.redis_client and not self._connected:
            try:
                self.redis_client = await redis.from_url(
                    self.settings.REDIS_URL,
                    decode_responses=True,
                    max_connections=10
                )
                # Test connection
                await self.redis_client.ping()
                self._connected = True
                logger.info("Connected to Redis")
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {str(e)}")
                self.redis_client = None
                self._connected = False
                raise
    
    async def disconnect(self):
        """Disconnect from Redis"""
        if self.redis_client:
            await self.redis_client.close()
            self.redis_client = None
            self._connected = False
            logger.info("Disconnected from Redis")
    
    async def _ensure_connection(self):
        """Ensure Redis connection is established"""
        if not self._connected or not self.redis_client:
            await self.connect()
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache"""
        try:
            await self._ensure_connection()
            if not self.redis_client:
                return None
            
            value = await self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Cache get error: {str(e)}")
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ) -> bool:
        """Set a value in cache"""
        try:
            await self._ensure_connection()
            if not self.redis_client:
                return False
            
            serialized = json.dumps(value)
            if ttl:
                await self.redis_client.setex(key, ttl, serialized)
            else:
                await self.redis_client.setex(key, self.default_ttl, serialized)
            return True
        except Exception as e:
            logger.error(f"Cache set error: {str(e)}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete a value from cache"""
        try:
            await self._ensure_connection()
            if not self.redis_client:
                return False
            
            await self.redis_client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Cache delete error: {str(e)}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        try:
            await self._ensure_connection()
            if not self.redis_client:
                return False
            
            return await self.redis_client.exists(key) > 0
        except Exception as e:
            logger.error(f"Cache exists error: {str(e)}")
            return False
    
    def generate_key(self, *args, **kwargs) -> str:
        """Generate a cache key from arguments"""
        key_string = json.dumps({
            "args": args,
            "kwargs": kwargs
        }, sort_keys=True)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    async def get_or_set(
        self,
        key: str,
        fetch_func,
        ttl: Optional[int] = None
    ) -> Any:
        """Get from cache or set if not exists"""
        # Try to get from cache
        cached = await self.get(key)
        if cached is not None:
            return cached
        
        # Fetch fresh data
        try:
            data = await fetch_func()
            await self.set(key, data, ttl)
            return data
        except Exception as e:
            logger.error(f"Cache get_or_set error: {str(e)}")
            return None
    
    async def clear_pattern(self, pattern: str) -> int:
        """Clear all keys matching a pattern"""
        try:
            await self._ensure_connection()
            if not self.redis_client:
                return 0
            
            keys = await self.redis_client.keys(pattern)
            if keys:
                return await self.redis_client.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Cache clear_pattern error: {str(e)}")
            return 0
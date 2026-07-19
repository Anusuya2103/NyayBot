from typing import Optional, List
from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cached_page import CachedPage

class CachedPageRepository:
    """Cached page repository for database operations"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, page_data: dict) -> CachedPage:
        """Create a new cached page"""
        page = CachedPage(**page_data)
        self.session.add(page)
        await self.session.flush()
        await self.session.refresh(page)
        return page
    
    async def get_by_url(self, url: str) -> Optional[CachedPage]:
        """Get cached page by URL"""
        result = await self.session.execute(
            select(CachedPage).where(
                CachedPage.url == url,
                CachedPage.is_valid == True
            )
        )
        return result.scalar_one_or_none()
    
    async def get_by_hash(self, content_hash: str) -> Optional[CachedPage]:
        """Get cached page by content hash"""
        result = await self.session.execute(
            select(CachedPage).where(
                CachedPage.content_hash == content_hash,
                CachedPage.is_valid == True
            )
        )
        return result.scalar_one_or_none()
    
    async def update_content(self, url: str, content: str, content_hash: str) -> None:
        """Update cached page content"""
        await self.session.execute(
            update(CachedPage)
            .where(CachedPage.url == url)
            .values(
                content=content,
                content_hash=content_hash,
                last_crawled_at=datetime.now(timezone.utc)
            )
        )
        await self.session.flush()
    
    async def mark_invalid(self, url: str, error_message: str = None) -> None:
        """Mark a cached page as invalid"""
        await self.session.execute(
            update(CachedPage)
            .where(CachedPage.url == url)
            .values(
                is_valid=False,
                error_message=error_message
            )
        )
        await self.session.flush()
    
    async def cleanup_expired(self) -> int:
        """Delete expired cached pages"""
        result = await self.session.execute(
            delete(CachedPage)
            .where(
                CachedPage.expires_at < datetime.now(timezone.utc)
            )
        )
        await self.session.flush()
        return result.rowcount
    
    async def search(self, query: str, limit: int = 20) -> List[CachedPage]:
        """Search cached pages by content"""
        # Simple search - in production use full-text search
        result = await self.session.execute(
            select(CachedPage)
            .where(
                and_(
                    CachedPage.is_valid == True,
                    or_(
                        CachedPage.title.ilike(f"%{query}%"),
                        CachedPage.content.ilike(f"%{query}%")
                    )
                )
            )
            .limit(limit)
        )
        return result.scalars().all()
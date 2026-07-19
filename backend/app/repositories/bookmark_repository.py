from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bookmark import Bookmark, BookmarkType
from app.repositories.base import BaseRepository

class BookmarkRepository(BaseRepository[Bookmark]):
    """Repository for bookmark operations"""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Bookmark, session)
    
    async def get_user_bookmarks(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        bookmark_type: Optional[BookmarkType] = None,
        is_pinned: Optional[bool] = None
    ) -> Tuple[List[Bookmark], int]:
        """Get user's bookmarks with pagination and filtering"""
        query = select(Bookmark).where(Bookmark.user_id == user_id)
        
        if bookmark_type:
            query = query.where(Bookmark.bookmark_type == bookmark_type)
        if is_pinned is not None:
            query = query.where(Bookmark.is_pinned == is_pinned)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar()
        
        # Get paginated results (pinned first, then by date)
        query = query.order_by(Bookmark.is_pinned.desc(), Bookmark.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(query)
        bookmarks = result.scalars().all()
        
        return list(bookmarks), total or 0
    
    async def get_bookmark_by_id(self, bookmark_id: UUID, user_id: UUID) -> Optional[Bookmark]:
        """Get bookmark by ID for a specific user"""
        query = select(Bookmark).where(
            and_(Bookmark.id == bookmark_id, Bookmark.user_id == user_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
    
    async def create_bookmark(self, user_id: UUID, **kwargs) -> Bookmark:
        """Create a new bookmark"""
        bookmark = Bookmark(user_id=user_id, **kwargs)
        self.session.add(bookmark)
        await self.session.flush()
        await self.session.refresh(bookmark)
        return bookmark
    
    async def update_bookmark(self, bookmark_id: UUID, user_id: UUID, **kwargs) -> Optional[Bookmark]:
        """Update bookmark"""
        bookmark = await self.get_bookmark_by_id(bookmark_id, user_id)
        if not bookmark:
            return None
        
        for key, value in kwargs.items():
            if hasattr(bookmark, key) and value is not None:
                setattr(bookmark, key, value)
        
        await self.session.flush()
        await self.session.refresh(bookmark)
        return bookmark
    
    async def delete_bookmark(self, bookmark_id: UUID, user_id: UUID) -> bool:
        """Delete bookmark"""
        bookmark = await self.get_bookmark_by_id(bookmark_id, user_id)
        if not bookmark:
            return False
        
        await self.session.delete(bookmark)
        await self.session.flush()
        return True
    
    async def get_pinned_bookmarks(self, user_id: UUID) -> List[Bookmark]:
        """Get all pinned bookmarks for a user"""
        query = select(Bookmark).where(
            and_(Bookmark.user_id == user_id, Bookmark.is_pinned == True)
        ).order_by(Bookmark.created_at.desc())
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def search_bookmarks(
        self,
        user_id: UUID,
        search_query: str,
        limit: int = 20
    ) -> List[Bookmark]:
        """Search bookmarks by title or notes"""
        query = select(Bookmark).where(
            and_(
                Bookmark.user_id == user_id,
                or_(
                    Bookmark.title.ilike(f"%{search_query}%"),
                    Bookmark.notes.ilike(f"%{search_query}%")
                )
            )
        ).limit(limit)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
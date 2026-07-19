from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import logging
import uuid

from app.auth.dependencies import get_current_user
from app.database.database import get_session
from app.models.user import User
from app.models.bookmark import BookmarkType
from app.repositories.bookmark_repository import BookmarkRepository
from app.schemas.bookmark import (
    BookmarkCreate, BookmarkUpdate, BookmarkResponse,
    BookmarkListResponse
)

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
logger = logging.getLogger(__name__)

@router.post("", response_model=BookmarkResponse)
async def create_bookmark(
    bookmark_data: BookmarkCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Create a bookmark"""
    bookmark_repo = BookmarkRepository(session)
    
    bookmark = await bookmark_repo.create_bookmark(
        user_id=current_user.id,
        **bookmark_data.dict()
    )
    
    return BookmarkResponse.model_validate(bookmark)

@router.get("", response_model=BookmarkListResponse)
async def get_bookmarks(
    limit: int = 50,
    offset: int = 0,
    bookmark_type: Optional[str] = None,
    is_pinned: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's bookmarks"""
    bookmark_repo = BookmarkRepository(session)
    
    # Convert string enum
    bm_type = BookmarkType(bookmark_type) if bookmark_type else None
    
    bookmarks, total = await bookmark_repo.get_user_bookmarks(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        bookmark_type=bm_type,
        is_pinned=is_pinned
    )
    
    return BookmarkListResponse(
        bookmarks=[BookmarkResponse.model_validate(b) for b in bookmarks],
        total=total,
        limit=limit,
        offset=offset
    )

@router.get("/pinned", response_model=List[BookmarkResponse])
async def get_pinned_bookmarks(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's pinned bookmarks"""
    bookmark_repo = BookmarkRepository(session)
    bookmarks = await bookmark_repo.get_pinned_bookmarks(current_user.id)
    
    return [BookmarkResponse.model_validate(b) for b in bookmarks]

@router.get("/search", response_model=List[BookmarkResponse])
async def search_bookmarks(
    q: str,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Search bookmarks"""
    if not q or len(q.strip()) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query must be at least 2 characters"
        )
    
    bookmark_repo = BookmarkRepository(session)
    bookmarks = await bookmark_repo.search_bookmarks(
        user_id=current_user.id,
        search_query=q,
        limit=limit
    )
    
    return [BookmarkResponse.model_validate(b) for b in bookmarks]

@router.get("/{bookmark_id}", response_model=BookmarkResponse)
async def get_bookmark(
    bookmark_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get bookmark by ID"""
    bookmark_repo = BookmarkRepository(session)
    bookmark = await bookmark_repo.get_bookmark_by_id(bookmark_id, current_user.id)
    
    if not bookmark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found"
        )
    
    return BookmarkResponse.model_validate(bookmark)

@router.put("/{bookmark_id}", response_model=BookmarkResponse)
async def update_bookmark(
    bookmark_id: uuid.UUID,
    update_data: BookmarkUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Update bookmark"""
    bookmark_repo = BookmarkRepository(session)
    
    bookmark = await bookmark_repo.update_bookmark(
        bookmark_id=bookmark_id,
        user_id=current_user.id,
        **update_data.dict(exclude_unset=True)
    )
    
    if not bookmark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found"
        )
    
    return BookmarkResponse.model_validate(bookmark)

@router.delete("/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bookmark(
    bookmark_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete bookmark"""
    bookmark_repo = BookmarkRepository(session)
    success = await bookmark_repo.delete_bookmark(bookmark_id, current_user.id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bookmark not found"
        )
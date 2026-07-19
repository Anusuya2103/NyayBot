from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy import select, update, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatSession, ChatMessage, MessageRole

class ChatRepository:
    """Chat repository for database operations"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create_session(
        self,
        user_id: UUID,
        title: str = None,
        language: str = "en",
        extra_data: Dict[str, Any] = None
    ) -> ChatSession:
        """Create a new chat session"""
        session = ChatSession(
            user_id=user_id,
            title=title or "New Chat",
            language=language,
            extra_data=extra_data or {}
        )
        self.session.add(session)
        await self.session.flush()
        await self.session.refresh(session)
        return session
    
    async def get_session(self, session_id: UUID, user_id: UUID) -> Optional[ChatSession]:
        """Get chat session by ID"""
        result = await self.session.execute(
            select(ChatSession).where(
                ChatSession.id == session_id,
                ChatSession.user_id == user_id,
                ChatSession.is_active == True
            )
        )
        return result.scalar_one_or_none()
    
    async def get_user_sessions(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0
    ) -> tuple[List[ChatSession], int]:
        """Get user's chat sessions"""
        # Get total count
        query = select(ChatSession).where(
            ChatSession.user_id == user_id,
            ChatSession.is_active == True
        )
        total_result = await self.session.execute(query)
        total = len(total_result.scalars().all())
        
        # Get sessions with pagination
        query = query.order_by(desc(ChatSession.created_at)).limit(limit).offset(offset)
        result = await self.session.execute(query)
        sessions = result.scalars().all()
        
        return sessions, total
    
    async def update_session_title(self, session_id: UUID, title: str) -> None:
        """Update chat session title"""
        await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .values(title=title, updated_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
    
    async def delete_session(self, session_id: UUID) -> None:
        """Soft delete chat session"""
        await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
    
    async def add_message(
        self,
        session_id: UUID,
        role: MessageRole,
        content: str,
        citations: List[Dict[str, Any]] = None,
        extra_data: Dict[str, Any] = None
    ) -> ChatMessage:
        """Add a message to chat session"""
        message = ChatMessage(
            session_id=session_id,
            role=role,
            content=content,
            citations=citations or [],
            extra_data=extra_data or {}
        )
        self.session.add(message)
        await self.session.flush()
        await self.session.refresh(message)
        return message
    
    async def get_session_messages(
        self,
        session_id: UUID,
        limit: int = 100
    ) -> List[ChatMessage]:
        """Get messages from a chat session"""
        result = await self.session.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
            .limit(limit)
        )
        return result.scalars().all()
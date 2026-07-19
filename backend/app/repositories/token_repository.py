from typing import Optional
from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy import select, update, delete, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.token import RefreshToken

class TokenRepository:
    """Token repository for database operations"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create_refresh_token(
        self,
        user_id: UUID,
        token: str,
        expires_at: datetime,
        ip_address: str = None,
        user_agent: str = None
    ) -> RefreshToken:
        """Create a new refresh token"""
        # Hash the token for storage (optional)
        refresh_token = RefreshToken(
            user_id=user_id,
            token_hash=token,  # In production, hash this
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent
        )
        self.session.add(refresh_token)
        await self.session.flush()
        await self.session.refresh(refresh_token)
        return refresh_token
    
    async def get_refresh_token(self, token: str) -> Optional[RefreshToken]:
        """Get refresh token by token"""
        result = await self.session.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token,
                RefreshToken.revoked_at.is_(None)
            )
        )
        return result.scalar_one_or_none()
    
    async def revoke_refresh_token(self, token: str) -> None:
        """Revoke a refresh token"""
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == token)
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
    
    async def revoke_all_user_tokens(self, user_id: UUID) -> None:
        """Revoke all refresh tokens for a user"""
        await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None)
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
    
    async def delete_expired_tokens(self) -> int:
        """Delete expired refresh tokens"""
        result = await self.session.execute(
            delete(RefreshToken)
            .where(RefreshToken.expires_at < datetime.now(timezone.utc))
        )
        await self.session.flush()
        return result.rowcount
from typing import Optional
from uuid import UUID
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.config.config import get_settings

settings = get_settings()

class UserRepository:
    """User repository for database operations"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, email: str, hashed_password: str, full_name: str) -> User:
        """Create a new user"""
        user = User(
            email=email,
            hashed_password=hashed_password,
            full_name=full_name
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user
    
    async def get_by_id(self, user_id: UUID) -> Optional[User]:
        """Get user by ID"""
        result = await self.session.execute(
            select(User).where(
                User.id == user_id,
                User.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email (case-insensitive)"""
        result = await self.session.execute(
            select(User).where(
                func.lower(User.email) == email.lower(),
                User.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()
    
    async def update_last_login(self, user_id: UUID) -> None:
        """Update user's last login timestamp"""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
    
    async def increment_failed_logins(self, user_id: UUID) -> None:
        """Increment failed login count and lock account if needed"""
        user = await self.get_by_id(user_id)
        if not user:
            return
        
        new_count = user.failed_login_count + 1
        updates = {
            "failed_login_count": new_count
        }
        
        # Lock account if max attempts exceeded
        if new_count >= settings.MAX_LOGIN_ATTEMPTS:
            updates["locked_until"] = datetime.now(timezone.utc) + timedelta(
                minutes=settings.ACCOUNT_LOCKOUT_DURATION_MINUTES
            )
        
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(**updates)
        )
        await self.session.flush()
    
    async def reset_failed_logins(self, user_id: UUID) -> None:
        """Reset failed login count and unlock account"""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                failed_login_count=0,
                locked_until=None
            )
        )
        await self.session.flush()
    
    async def update_password(self, user_id: UUID, new_hashed_password: str) -> None:
        """Update user password"""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                hashed_password=new_hashed_password,
                updated_at=datetime.now(timezone.utc)
            )
        )
        await self.session.flush()
    
    async def soft_delete(self, user_id: UUID) -> None:
        """Soft delete a user"""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.flush()
from typing import Optional, Annotated
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.auth.jwt_handler import JWTTokenService
from app.auth.password import PasswordService
from app.database.database import get_session
from app.repositories.user_repository import UserRepository
from app.repositories.token_repository import TokenRepository
from app.models.user import User

# Remove direct import of AuthenticationService to avoid circular import
# We'll use a factory function pattern instead

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False
)

def get_jwt_service() -> JWTTokenService:
    """Dependency for JWT service"""
    return JWTTokenService()

def get_password_service() -> PasswordService:
    """Dependency for password service"""
    return PasswordService()

async def get_user_repository(
    session: AsyncSession = Depends(get_session)
) -> UserRepository:
    """Dependency for user repository"""
    return UserRepository(session)

async def get_token_repository(
    session: AsyncSession = Depends(get_session)
) -> TokenRepository:
    """Dependency for token repository"""
    return TokenRepository(session)

# Authentication service will be provided via a separate factory
# This avoids circular imports

async def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    jwt_service: JWTTokenService = Depends(get_jwt_service),
    user_repository: UserRepository = Depends(get_user_repository)
) -> User:
    """Get current authenticated user from JWT token"""
    
    # If token not provided, try to get from cookie
    if not token:
        token = request.cookies.get("access_token")
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify token
    payload = jwt_service.decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user ID from token
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        user_uuid = UUID(user_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user from database
    user = await user_repository.get_by_id(user_uuid)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    # Store user ID in request state for rate limiting
    request.state.user_id = user_uuid
    
    return user

async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return current_user

async def get_current_superuser(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Get current superuser"""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required"
        )
    return current_user

get_current_admin_user = get_current_superuser
from typing import Optional, Tuple
from datetime import datetime, timezone, timedelta
from uuid import UUID
import logging
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt_handler import JWTTokenService
from app.auth.password import PasswordService
# Remove circular import - don't import from dependencies
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.token_repository import TokenRepository
from app.schemas.auth import LoginRequest, LoginResponse, TokenResponse
from app.config.logging import get_logger

logger = get_logger(__name__)

class AuthenticationService:
    """Core authentication service"""
    
    def __init__(
        self,
        user_repository: UserRepository,
        token_repository: TokenRepository,
        jwt_service: JWTTokenService,
        password_service: PasswordService
    ):
        self.user_repository = user_repository
        self.token_repository = token_repository
        self.jwt_service = jwt_service
        self.password_service = password_service
    
    async def authenticate_user(
        self,
        email: str,
        password: str,
        ip_address: str,
        user_agent: str
    ) -> Tuple[LoginResponse, str]:
        """Authenticate user and generate tokens"""
        
        # Get user by email
        user = await self.user_repository.get_by_email(email)
        if not user:
            logger.warning(f"Login attempt with non-existent email: {email}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Check if account is locked
        if user.locked_until and user.locked_until > datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account locked until {user.locked_until}"
            )
        
        # Verify password
        if not self.password_service.verify_password(password, user.hashed_password):
            # Increment failed login attempts
            await self.user_repository.increment_failed_logins(user.id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Check if user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled"
            )
        
        # Reset failed login count on successful login
        if user.failed_login_count > 0:
            await self.user_repository.reset_failed_logins(user.id)
        
        # Generate tokens
        access_token = self.jwt_service.create_access_token(
            user_id=user.id,
            email=user.email
        )
        
        refresh_token = self.jwt_service.create_refresh_token(
            user_id=user.id,
            email=user.email
        )
        
        # Store refresh token in database
        await self.token_repository.create_refresh_token(
            user_id=user.id,
            token=refresh_token,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        # Update last login
        await self.user_repository.update_last_login(user.id)
        
        logger.info(f"User logged in successfully: {user.email}")
        
        # ✅ RETURN REFRESH TOKEN IN RESPONSE
        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,  # ✅ ADD THIS LINE
            token_type="bearer",
            expires_in=self.jwt_service.access_token_expire_minutes * 60,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name
        ), refresh_token
    
    async def refresh_access_token(
        self,
        refresh_token: str,
        ip_address: str,
        user_agent: str
    ) -> TokenResponse:
        """Refresh access token using refresh token"""
        
        # Validate refresh token exists
        if not refresh_token:
            logger.warning("Refresh token missing")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token required"
            )
        
        # Validate refresh token
        try:
            payload = self.jwt_service.decode_token(refresh_token)
            if not payload or payload.get("type") != "refresh":
                logger.warning("Invalid refresh token type")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid refresh token"
                )
        except Exception as e:
            logger.error(f"Refresh token decode error: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        user_id = UUID(payload["sub"])
        email = payload.get("email")
        
        # Check if refresh token exists and is not revoked
        stored_token = await self.token_repository.get_refresh_token(refresh_token)
        if not stored_token or stored_token.revoked_at:
            logger.warning(f"Refresh token revoked or not found for user: {user_id}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token revoked"
            )
        
        # Check if user still exists and is active
        user = await self.user_repository.get_by_id(user_id)
        if not user or not user.is_active:
            logger.warning(f"User not found or inactive: {user_id}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User inactive or not found"
            )
        
        # Generate new access token
        access_token = self.jwt_service.create_access_token(
            user_id=user_id,
            email=email
        )
        
        # Revoke old refresh token and create new one (token rotation)
        await self.token_repository.revoke_refresh_token(refresh_token)
        
        # Create new refresh token
        new_refresh_token = self.jwt_service.create_refresh_token(
            user_id=user_id,
            email=email
        )
        
        await self.token_repository.create_refresh_token(
            user_id=user_id,
            token=new_refresh_token,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        logger.info(f"Access token refreshed for user: {email}")
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=self.jwt_service.access_token_expire_minutes * 60,
            refresh_token=new_refresh_token
        )
    
    async def logout(self, user_id: UUID, refresh_token: str) -> None:
        """Logout user by revoking refresh token"""
        if not refresh_token:
            logger.warning(f"Logout attempted without refresh token for user: {user_id}")
            return
        
        await self.token_repository.revoke_refresh_token(refresh_token)
        logger.info(f"User logged out: {user_id}")
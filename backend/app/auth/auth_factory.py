"""Factory for creating authentication service instances"""
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.auth import AuthenticationService
from app.auth.jwt_handler import JWTTokenService
from app.auth.password import PasswordService
from app.auth.dependencies import (
    get_user_repository,
    get_token_repository,
    get_jwt_service,
    get_password_service
)
from app.repositories.user_repository import UserRepository
from app.repositories.token_repository import TokenRepository

async def get_auth_service(
    user_repository: UserRepository = Depends(get_user_repository),
    token_repository: TokenRepository = Depends(get_token_repository),
    jwt_service: JWTTokenService = Depends(get_jwt_service),
    password_service: PasswordService = Depends(get_password_service)
) -> AuthenticationService:
    """Factory function to create AuthenticationService instance"""
    return AuthenticationService(
        user_repository=user_repository,
        token_repository=token_repository,
        jwt_service=jwt_service,
        password_service=password_service
    )
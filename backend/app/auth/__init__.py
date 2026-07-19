"""Authentication module for NyayBot"""

from app.auth.auth import AuthenticationService
from app.auth.dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_superuser,
    get_jwt_service,
    get_password_service,
    get_user_repository,
    get_token_repository,
    oauth2_scheme
)
from app.auth.jwt_handler import JWTTokenService
from app.auth.password import PasswordService

__all__ = [
    "AuthenticationService",
    "get_current_user",
    "get_current_active_user",
    "get_current_superuser",
    "get_jwt_service",
    "get_password_service",
    "get_user_repository",
    "get_token_repository",
    "oauth2_scheme",
    "JWTTokenService",
    "PasswordService",
]
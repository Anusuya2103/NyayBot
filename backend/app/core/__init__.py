"""Core module for NyayBot"""

from app.core.exceptions import (
    NyayBotException,
    AuthenticationError,
    TokenExpiredError,
    InsufficientPermissionsError,
    UserNotFoundError,
    RateLimitExceeded,
    ResourceNotFoundError
)

__all__ = [
    "NyayBotException",
    "AuthenticationError",
    "TokenExpiredError",
    "InsufficientPermissionsError",
    "UserNotFoundError",
    "RateLimitExceeded",
    "ResourceNotFoundError",
]
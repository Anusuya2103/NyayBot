from typing import Optional, Dict, Any

class NyayBotException(Exception):
    """Base exception for NyayBot"""
    
    def __init__(
        self,
        message: str,
        error_code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)

class AuthenticationError(NyayBotException):
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict] = None):
        super().__init__(message, "AUTH_ERROR", 401, details)

class TokenExpiredError(NyayBotException):
    def __init__(self, message: str = "Token has expired", details: Optional[Dict] = None):
        super().__init__(message, "TOKEN_EXPIRED", 401, details)

class InsufficientPermissionsError(NyayBotException):
    def __init__(self, message: str = "Insufficient permissions", details: Optional[Dict] = None):
        super().__init__(message, "FORBIDDEN", 403, details)

class UserNotFoundError(NyayBotException):
    def __init__(self, user_id: Optional[str] = None, email: Optional[str] = None):
        identifier = user_id or email or "unknown"
        super().__init__(f"User not found: {identifier}", "USER_NOT_FOUND", 404)

class RateLimitExceeded(NyayBotException):
    def __init__(self, retry_after: int, details: Optional[Dict] = None):
        super().__init__(
            f"Rate limit exceeded. Retry after {retry_after} seconds.",
            "RATE_LIMIT_EXCEEDED",
            429,
            details or {"retry_after": retry_after}
        )

class ResourceNotFoundError(NyayBotException):
    def __init__(self, resource: str, identifier: str):
        super().__init__(
            f"{resource} not found: {identifier}",
            "RESOURCE_NOT_FOUND",
            404
        )
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
import logging

# Fix imports
from app.auth import (
    AuthenticationService,
    get_current_user,
    get_jwt_service,
    get_password_service,
    get_user_repository,
    get_token_repository
)
# Import factory
from app.auth.auth_factory import get_auth_service
from app.auth.password import PasswordService
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    LoginRequest, LoginResponse, RegisterRequest, 
    TokenResponse, RefreshTokenRequest, UserResponse
)
from app.database.database import get_session
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    session: AsyncSession = Depends(get_session),
    password_service: PasswordService = Depends(get_password_service)
):
    """Register a new user"""
    
    # Validate password strength
    is_valid, errors = password_service.validate_password_strength(request.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": errors}
        )
    
    # Check if user exists
    user_repo = UserRepository(session)
    existing_user = await user_repo.get_by_email(request.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password
    hashed_password = password_service.hash_password(request.password)
    
    # Create user
    user = await user_repo.create(
        email=request.email,
        hashed_password=hashed_password,
        full_name=request.full_name
    )
    
    # TODO: Send verification email
    
    return UserResponse.model_validate(user)

@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    response: Response,
    auth_service: AuthenticationService = Depends(get_auth_service),
    request_obj: Request = None
):
    """Login user and get access token"""
    
    # Get client info
    ip_address = request_obj.client.host if request_obj and request_obj.client else "unknown"
    user_agent = request_obj.headers.get("user-agent", "unknown") if request_obj else "unknown"
    
    # Authenticate
    login_response, refresh_token = await auth_service.authenticate_user(
        email=request.email,
        password=request.password,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    # Set refresh token as HttpOnly cookie
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",  # Changed from "strict" for better compatibility
        max_age=7 * 24 * 60 * 60,  # 7 days
        path="/api/v1/auth"
    )
    
    # Also include refresh token in response body for frontend to store
    login_response.refresh_token = refresh_token
    
    return login_response

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: RefreshTokenRequest,
    request_obj: Request,
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """Refresh access token"""
    
    # Get refresh token from cookie or request body
    refresh_token = request.refresh_token or request_obj.cookies.get("refresh_token")
    
    if not refresh_token:
        logger.warning("Refresh token missing in request")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required"
        )
    
    # Log token presence (not the actual token)
    logger.info(f"Refresh token received: {refresh_token[:20]}...")
    
    # Get client info
    ip_address = request_obj.client.host if request_obj.client else "unknown"
    user_agent = request_obj.headers.get("user-agent", "unknown")
    
    try:
        # Refresh token
        token_response = await auth_service.refresh_access_token(
            refresh_token=refresh_token,
            ip_address=ip_address,
            user_agent=user_agent
        )
        logger.info(f"Token refreshed successfully for user")
        return token_response
    except HTTPException as e:
        logger.warning(f"Refresh token failed: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during refresh: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request_obj: Request,
    current_user: User = Depends(get_current_user),
    auth_service: AuthenticationService = Depends(get_auth_service)
):
    """Logout user"""
    
    # Get refresh token from cookie
    refresh_token = request_obj.cookies.get("refresh_token")
    
    if refresh_token:
        await auth_service.logout(
            user_id=current_user.id,
            refresh_token=refresh_token
        )
    
    # Clear refresh token cookie
    response = Response()
    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth"
    )
    return response

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """Get current user information"""
    return UserResponse.model_validate(current_user)
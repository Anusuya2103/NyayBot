import pytest
from httpx import AsyncClient
from fastapi import status
from uuid import uuid4

from app.main import app
from app.database.database import get_session
from app.repositories.user_repository import UserRepository
from app.auth.password import PasswordService

@pytest.fixture
async def client():
    """Test client"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client

@pytest.fixture
async def test_user(session):
    """Create test user"""
    password_service = PasswordService()
    hashed_password = password_service.hash_password("Test123!")
    
    user_repo = UserRepository(session)
    user = await user_repo.create(
        email="test@example.com",
        hashed_password=hashed_password,
        full_name="Test User"
    )
    return user

@pytest.mark.asyncio
async def test_register_user(client):
    """Test user registration"""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "Test123!",
            "full_name": "New User"
        }
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["full_name"] == "New User"
    assert "id" in data

@pytest.mark.asyncio
async def test_register_duplicate_email(client, test_user):
    """Test registration with duplicate email"""
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "test@example.com",
            "password": "Test123!",
            "full_name": "Duplicate User"
        }
    )
    
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "already registered" in response.json()["detail"]

@pytest.mark.asyncio
async def test_login_success(client, test_user):
    """Test successful login"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "Test123!"
        }
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["email"] == "test@example.com"
    
    # Check refresh token cookie
    assert "refresh_token" in response.cookies

@pytest.mark.asyncio
async def test_login_invalid_credentials(client, test_user):
    """Test login with invalid credentials"""
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "WrongPassword!"
        }
    )
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "Invalid credentials" in response.json()["detail"]

@pytest.mark.asyncio
async def test_get_current_user(client, test_user):
    """Test getting current user info"""
    # Login first
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "Test123!"
        }
    )
    
    access_token = login_response.json()["access_token"]
    
    # Get user info
    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["full_name"] == "Test User"

@pytest.mark.asyncio
async def test_logout(client, test_user):
    """Test logout"""
    # Login
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "Test123!"
        }
    )
    
    access_token = login_response.json()["access_token"]
    refresh_token = login_response.cookies.get("refresh_token")
    
    # Logout
    response = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"}
    )
    
    assert response.status_code == status.HTTP_204_NO_CONTENT
    
    # Verify refresh token cookie is cleared
    assert "refresh_token" in response.cookies
    assert response.cookies["refresh_token"] == ""

@pytest.mark.asyncio
async def test_refresh_token(client, test_user):
    """Test token refresh"""
    # Login
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "Test123!"
        }
    )
    
    refresh_token = login_response.cookies.get("refresh_token")
    
    # Refresh
    response = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
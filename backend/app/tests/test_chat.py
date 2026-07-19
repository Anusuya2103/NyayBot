import pytest
from httpx import AsyncClient
from fastapi import status

from app.main import app

@pytest.mark.asyncio
async def test_send_message(client, auth_token):
    """Test sending a message"""
    response = await client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "message": "How do I file a consumer complaint?",
            "language": "en"
        }
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["role"] == "assistant"
    assert data["content"] is not None
    assert "id" in data

@pytest.mark.asyncio
async def test_get_chat_history(client, auth_token):
    """Test getting chat history"""
    # Send a message first to create history
    await client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"message": "Test message", "language": "en"}
    )
    
    # Get history
    response = await client.get(
        "/api/v1/chat/history",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "sessions" in data
    assert data["total"] >= 1

@pytest.mark.asyncio
async def test_get_chat_session(client, auth_token):
    """Test getting a specific chat session"""
    # Create a session
    create_response = await client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"message": "Test message", "language": "en"}
    )
    
    session_id = create_response.json()["session_id"]
    
    # Get the session
    response = await client.get(
        f"/api/v1/chat/{session_id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == session_id
    assert "messages" in data
    assert len(data["messages"]) >= 2  # User and assistant messages

@pytest.mark.asyncio
async def test_delete_chat_session(client, auth_token):
    """Test deleting a chat session"""
    # Create a session
    create_response = await client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"message": "Test message", "language": "en"}
    )
    
    session_id = create_response.json()["session_id"]
    
    # Delete the session
    response = await client.delete(
        f"/api/v1/chat/{session_id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    assert response.status_code == status.HTTP_204_NO_CONTENT
    
    # Verify it's deleted
    get_response = await client.get(
        f"/api/v1/chat/{session_id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    assert get_response.status_code == status.HTTP_404_NOT_FOUND
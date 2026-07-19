from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.auth.dependencies import get_current_user
from app.repositories.chat_repository import ChatRepository
from app.schemas.chat import (
    ChatMessageRequest, ChatMessageResponse,
    ChatSessionResponse, ChatListResponse
)
from app.database.database import get_session
from app.models.user import User
from app.models.chat import MessageRole
from app.agents.orchestrator import OrchestratorAgent
from app.agents.agent_factory import get_orchestrator

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("", response_model=ChatMessageResponse)
async def send_message(
    request: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    orchestrator: OrchestratorAgent = Depends(get_orchestrator)
):
    """Send a message to NyayBot"""
    
    chat_repo = ChatRepository(session)
    
    # Get or create session
    if request.session_id:
        chat_session = await chat_repo.get_session(request.session_id, current_user.id)
        if not chat_session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found"
            )
    else:
        chat_session = await chat_repo.create_session(
            user_id=current_user.id,
            language=request.language
        )
    
    # Save user message
    user_message = await chat_repo.add_message(
        session_id=chat_session.id,
        role=MessageRole.USER,
        content=request.message
    )
    
    # Process with orchestrator
    response_data = await orchestrator.process(
        user_input=request.message,
        user_id=current_user.id,
        language=request.language,
        session_id=chat_session.id
    )
    
    # Save assistant message
    assistant_message = await chat_repo.add_message(
        session_id=chat_session.id,
        role=MessageRole.ASSISTANT,
        content=response_data["response"],
        citations=response_data.get("citations", [])
    )
    
    # Update session title if it's first message
    if chat_session.title == "New Chat":
        await chat_repo.update_session_title(
            chat_session.id,
            request.message[:50] + "..."
        )
    
    # Return response - convert enum to string with .value
    return ChatMessageResponse(
        id=assistant_message.id,
        role=assistant_message.role.value,  # Convert enum to string
        content=assistant_message.content,
        citations=assistant_message.citations,
        created_at=assistant_message.created_at,
        session_id=chat_session.id
    )

@router.get("/history", response_model=ChatListResponse)
async def get_chat_history(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    limit: int = 50,
    offset: int = 0
):
    """Get user's chat history"""
    
    chat_repo = ChatRepository(session)
    sessions, total = await chat_repo.get_user_sessions(
        user_id=current_user.id,
        limit=limit,
        offset=offset
    )
    
    session_responses = []
    for chat_session in sessions:
        messages = await chat_repo.get_session_messages(chat_session.id, limit=10)
        session_responses.append(
            ChatSessionResponse(
                id=chat_session.id,
                title=chat_session.title,
                language=chat_session.language,
                messages=[
                    ChatMessageResponse.model_validate(msg) 
                    for msg in messages
                ],
                created_at=chat_session.created_at,
                updated_at=chat_session.updated_at
            )
        )
    
    return ChatListResponse(
        sessions=session_responses,
        total=total,
        limit=limit,
        offset=offset
    )

@router.get("/{session_id}", response_model=ChatSessionResponse)
async def get_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get a specific chat session"""
    
    chat_repo = ChatRepository(session)
    chat_session = await chat_repo.get_session(session_id, current_user.id)
    
    if not chat_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    messages = await chat_repo.get_session_messages(chat_session.id)
    
    return ChatSessionResponse(
        id=chat_session.id,
        title=chat_session.title,
        language=chat_session.language,
        messages=[
            ChatMessageResponse.model_validate(msg) 
            for msg in messages
        ],
        created_at=chat_session.created_at,
        updated_at=chat_session.updated_at
    )

@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete a chat session"""
    
    chat_repo = ChatRepository(session)
    chat_session = await chat_repo.get_session(session_id, current_user.id)
    
    if not chat_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    await chat_repo.delete_session(chat_session.id)
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import logging
import os
import uuid
from datetime import datetime

from app.auth.dependencies import get_current_user
from app.database.database import get_session
from app.models.user import User
from app.models.document import Document, DocumentType, DocumentStatus
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import (
    DocumentCreate, DocumentUpdate, DocumentResponse,
    DocumentListResponse, DocumentUploadResponse
)
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(..., description="Document file"),
    title: str = Form(..., description="Document title"),
    description: Optional[str] = Form(None, description="Document description"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Upload a legal document"""
    
    # Validate file type
    file_extension = file.filename.split('.')[-1].lower() if file.filename else ""
    allowed_extensions = ['pdf', 'docx', 'txt', 'jpg', 'jpeg', 'png']
    
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not allowed. Allowed types: {', '.join(allowed_extensions)}"
        )
    
    # Map extension to DocumentType
    type_mapping = {
        'pdf': DocumentType.PDF,
        'docx': DocumentType.DOCX,
        'txt': DocumentType.TXT,
        'jpg': DocumentType.IMAGE,
        'jpeg': DocumentType.IMAGE,
        'png': DocumentType.IMAGE
    }
    document_type = type_mapping.get(file_extension, DocumentType.OTHER)
    
    # Create upload directory if it doesn't exist
    upload_dir = f"uploads/{current_user.id}"
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique filename
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(upload_dir, unique_filename)
    
    # Save file
    try:
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        file_size = len(content)
    except Exception as e:
        logger.error(f"Failed to save file: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save file"
        )
    
    # Create document record
    doc_repo = DocumentRepository(session)
    document = await doc_repo.create_document(
        user_id=current_user.id,
        title=title,
        description=description,
        file_type=document_type,
        file_size=file_size,
        file_path=file_path,
        status=DocumentStatus.PENDING
    )
    
    # TODO: Process document asynchronously (extract text, generate embeddings)
    # This should be done in a background task
    
    return DocumentUploadResponse(
        id=document.id,
        title=document.title,
        file_type=document.file_type.value,
        status=document.status.value,
        message="Document uploaded successfully. Processing will begin shortly."
    )

@router.get("", response_model=DocumentListResponse)
async def get_documents(
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    file_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's documents"""
    doc_repo = DocumentRepository(session)
    
    # Convert string enums
    doc_status = DocumentStatus(status) if status else None
    doc_type = DocumentType(file_type) if file_type else None
    
    documents, total = await doc_repo.get_user_documents(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        status=doc_status,
        file_type=doc_type
    )
    
    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(doc) for doc in documents],
        total=total,
        limit=limit,
        offset=offset
    )

@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get document by ID"""
    doc_repo = DocumentRepository(session)
    document = await doc_repo.get_document_with_chunks(document_id, current_user.id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    return DocumentResponse.model_validate(document)

@router.put("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: uuid.UUID,
    update_data: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Update document metadata"""
    doc_repo = DocumentRepository(session)
    document = await doc_repo.get_by_id(document_id)
    
    if not document or document.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Update fields
    if update_data.title:
        document.title = update_data.title
    if update_data.description is not None:
        document.description = update_data.description
    if update_data.doc_metadata is not None:
        document.doc_metadata = update_data.doc_metadata
    
    await session.flush()
    await session.refresh(document)
    
    return DocumentResponse.model_validate(document)

@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete document"""
    doc_repo = DocumentRepository(session)
    document = await doc_repo.get_by_id(document_id)
    
    if not document or document.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Delete file from filesystem
    try:
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
    except Exception as e:
        logger.error(f"Failed to delete file: {str(e)}")
    
    # Delete from database
    await session.delete(document)
    await session.flush()

@router.get("/{document_id}/chunks")
async def get_document_chunks(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get document chunks"""
    doc_repo = DocumentRepository(session)
    document = await doc_repo.get_document_with_chunks(document_id, current_user.id)
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    chunks = await doc_repo.get_document_chunks(document_id)
    return {
        "document_id": document_id,
        "chunks": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "page_number": chunk.page_number,
                "section": chunk.section
            }
            for chunk in chunks
        ]
    }

@router.post("/search")
async def search_documents(
    query: str,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Search in user's documents"""
    if not query or len(query.strip()) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query must be at least 2 characters"
        )
    
    doc_repo = DocumentRepository(session)
    results = await doc_repo.search_chunks(
        user_id=current_user.id,
        search_query=query,
        limit=limit
    )
    
    return {
        "query": query,
        "results": [
            {
                "chunk": chunk.content,
                "document_id": doc.id,
                "document_title": doc.title,
                "page_number": chunk.page_number,
                "section": chunk.section
            }
            for chunk, doc in results
        ]
    }
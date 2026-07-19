from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import logging
import uuid

from app.auth.dependencies import get_current_user
from app.database.database import get_session
from app.models.user import User
from app.models.complaint import ComplaintStatus, ComplaintType
from app.repositories.complaint_repository import ComplaintRepository
from app.schemas.complaint import (
    ComplaintCreate, ComplaintUpdate, ComplaintResponse,
    ComplaintTemplateResponse, ComplaintListResponse
)

router = APIRouter(prefix="/complaints", tags=["complaints"])
logger = logging.getLogger(__name__)

@router.post("", response_model=ComplaintResponse)
async def create_complaint(
    complaint_data: ComplaintCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Create a new complaint"""
    complaint_repo = ComplaintRepository(session)
    
    # Get template if provided
    template_used = None
    if complaint_data.template_id:
        template = await complaint_repo.get_template_by_id(complaint_data.template_id)
        if template:
            template_used = template.name
    
    complaint = await complaint_repo.create_complaint(
        user_id=current_user.id,
        **complaint_data.dict(),
        template_used=template_used
    )
    
    return ComplaintResponse.model_validate(complaint)

@router.get("", response_model=ComplaintListResponse)
async def get_complaints(
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    complaint_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's complaints"""
    complaint_repo = ComplaintRepository(session)
    
    # Convert string enums
    comp_status = ComplaintStatus(status) if status else None
    comp_type = ComplaintType(complaint_type) if complaint_type else None
    
    complaints, total = await complaint_repo.get_user_complaints(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        status=comp_status,
        complaint_type=comp_type
    )
    
    return ComplaintListResponse(
        complaints=[ComplaintResponse.model_validate(c) for c in complaints],
        total=total,
        limit=limit,
        offset=offset
    )

@router.get("/{complaint_id}", response_model=ComplaintResponse)
async def get_complaint(
    complaint_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get complaint by ID"""
    complaint_repo = ComplaintRepository(session)
    complaint = await complaint_repo.get_complaint_by_id(complaint_id, current_user.id)
    
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found"
        )
    
    return ComplaintResponse.model_validate(complaint)

@router.put("/{complaint_id}", response_model=ComplaintResponse)
async def update_complaint(
    complaint_id: uuid.UUID,
    update_data: ComplaintUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Update complaint"""
    complaint_repo = ComplaintRepository(session)
    
    # Convert status if provided
    status = None
    if update_data.status:
        try:
            status = ComplaintStatus(update_data.status)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {update_data.status}"
            )
    
    complaint = await complaint_repo.update_complaint_status(
        complaint_id=complaint_id,
        status=status or ComplaintStatus.DRAFT,
        **update_data.dict(exclude_unset=True, exclude={'status'})
    )
    
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found"
        )
    
    return ComplaintResponse.model_validate(complaint)

@router.delete("/{complaint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_complaint(
    complaint_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete complaint"""
    complaint_repo = ComplaintRepository(session)
    complaint = await complaint_repo.get_complaint_by_id(complaint_id, current_user.id)
    
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found"
        )
    
    await session.delete(complaint)
    await session.flush()

@router.get("/templates", response_model=List[ComplaintTemplateResponse])
async def get_templates(
    complaint_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get complaint templates"""
    complaint_repo = ComplaintRepository(session)
    
    comp_type = ComplaintType(complaint_type) if complaint_type else None
    templates = await complaint_repo.get_active_templates(comp_type)
    
    return [ComplaintTemplateResponse.model_validate(t) for t in templates]

@router.get("/templates/{template_id}", response_model=ComplaintTemplateResponse)
async def get_template(
    template_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get template by ID"""
    complaint_repo = ComplaintRepository(session)
    template = await complaint_repo.get_template_by_id(template_id)
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    return ComplaintTemplateResponse.model_validate(template)
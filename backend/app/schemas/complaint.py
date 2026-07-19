from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class ComplaintType(str):
    CONSUMER = "consumer"
    CYBER_CRIME = "cyber_crime"
    PROPERTY = "property"
    WOMEN_SAFETY = "women_safety"
    EMPLOYMENT = "employment"
    POLICE = "police"
    RTI = "rti"
    COURT_PETITION = "court_petition"
    OTHER = "other"

class ComplaintStatus(str):
    DRAFT = "draft"
    PENDING = "pending"
    FILED = "filed"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    CLOSED = "closed"

class ComplaintBase(BaseModel):
    """Base complaint schema"""
    complaint_type: str
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    respondent_name: Optional[str] = None
    respondent_address: Optional[str] = None
    incident_date: Optional[str] = None
    incident_location: Optional[str] = None
    amount_involved: Optional[str] = None
    additional_details: dict = {}

class ComplaintCreate(ComplaintBase):
    """Schema for creating a complaint"""
    template_id: Optional[UUID] = None

class ComplaintUpdate(BaseModel):
    """Schema for updating a complaint"""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    content: Optional[str] = None
    status: Optional[str] = None
    respondent_name: Optional[str] = None
    respondent_address: Optional[str] = None
    notes: Optional[str] = None
    follow_up_date: Optional[str] = None
    additional_details: Optional[dict] = None

class ComplaintResponse(ComplaintBase):
    """Schema for complaint response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: UUID
    status: str
    template_used: Optional[str] = None
    pdf_path: Optional[str] = None
    docx_path: Optional[str] = None
    filed_date: Optional[str] = None
    reference_number: Optional[str] = None
    follow_up_date: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class ComplaintTemplateBase(BaseModel):
    """Base complaint template schema"""
    name: str = Field(..., min_length=1, max_length=255)
    complaint_type: str
    description: Optional[str] = None
    template_content: str = Field(..., min_length=1)
    placeholders: List[str] = []
    instructions: Optional[str] = None

class ComplaintTemplateCreate(ComplaintTemplateBase):
    """Schema for creating a complaint template"""
    pass

class ComplaintTemplateResponse(ComplaintTemplateBase):
    """Schema for complaint template response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    is_active: bool = True
    version: str = "1.0"
    created_at: datetime
    updated_at: datetime

class ComplaintListResponse(BaseModel):
    """Schema for complaint list response"""
    complaints: List[ComplaintResponse]
    total: int
    limit: int
    offset: int
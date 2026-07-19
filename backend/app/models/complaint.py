from sqlalchemy import Column, String, Text, JSON, ForeignKey, Enum, Boolean, Integer, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database.base import BaseModel

class ComplaintType(str, enum.Enum):
    CONSUMER = "consumer"
    CYBER_CRIME = "cyber_crime"
    PROPERTY = "property"
    WOMEN_SAFETY = "women_safety"
    EMPLOYMENT = "employment"
    POLICE = "police"
    RTI = "rti"
    COURT_PETITION = "court_petition"
    OTHER = "other"

class ComplaintStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    FILED = "filed"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    CLOSED = "closed"

class Complaint(BaseModel):
    """Complaint model for drafted legal complaints"""
    __tablename__ = "complaints"
    
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_type = Column(Enum(ComplaintType), nullable=False)
    title = Column(String(255), nullable=False)
    status = Column(Enum(ComplaintStatus), default=ComplaintStatus.DRAFT, nullable=False)
    
    # Content
    content = Column(Text, nullable=False)  # The drafted complaint text
    template_used = Column(String(100), nullable=True)
    
    # Metadata
    respondent_name = Column(String(255), nullable=True)
    respondent_address = Column(Text, nullable=True)
    incident_date = Column(String(50), nullable=True)
    incident_location = Column(String(255), nullable=True)
    amount_involved = Column(String(100), nullable=True)
    additional_details = Column(JSON, default={})
    
    # File outputs
    pdf_path = Column(String(512), nullable=True)
    docx_path = Column(String(512), nullable=True)
    
    # Tracking
    filed_date = Column(String(50), nullable=True)
    reference_number = Column(String(100), nullable=True, unique=True)
    follow_up_date = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)
    
    # Relationships
    user = relationship("User", backref="complaints")
    
    __table_args__ = (
        Index("ix_complaints_user_status", "user_id", "status"),
        Index("ix_complaints_type", "complaint_type"),
        Index("ix_complaints_created_at", "created_at"),
    )

class ComplaintTemplate(BaseModel):
    """Pre-defined complaint templates"""
    __tablename__ = "complaint_templates"
    
    name = Column(String(255), nullable=False)
    complaint_type = Column(Enum(ComplaintType), nullable=False)
    description = Column(Text, nullable=True)
    template_content = Column(Text, nullable=False)  # Template with placeholders
    placeholders = Column(JSON, default=[])  # List of placeholder fields
    instructions = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    version = Column(String(20), default="1.0")
    
    __table_args__ = (
        Index("ix_complaint_templates_type", "complaint_type"),
        Index("ix_complaint_templates_active", "is_active"),
    )
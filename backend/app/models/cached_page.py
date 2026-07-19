from sqlalchemy import Column, String, Text, DateTime, Boolean, Index, JSON
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timezone

from app.database.base import BaseModel

class CachedPage(BaseModel):
    """Cached web page model"""
    __tablename__ = "cached_pages"
    
    url = Column(String(500), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=True)
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)
    content_type = Column(String(100), nullable=True)
    last_crawled_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=True)
    is_valid = Column(Boolean, default=True, nullable=False)
    error_message = Column(Text, nullable=True)
    domain = Column(String(255), nullable=True, index=True)
    extra_data = Column(JSON, default={})  # Renamed from page_metadata
    
    __table_args__ = (
        Index("ix_cached_pages_url_hash", "url", "content_hash"),
        Index("ix_cached_pages_domain_valid", "domain", "is_valid"),
        Index("ix_cached_pages_expires_at", "expires_at"),
    )
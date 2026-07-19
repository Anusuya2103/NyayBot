"""
Pydantic schemas for authority management.

Features:
  - Tamil/English support
  - GPS coordinates
  - Validation
  - Bulk import
"""

from __future__ import annotations

from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime


class AuthorityBase(BaseModel):
    """Base authority schema with Tamil/English support"""
    name: str = Field(..., description="Authority name (English)", min_length=1, max_length=255)
    name_tamil: Optional[str] = Field(None, description="Authority name (Tamil)", max_length=255)
    type: str = Field(..., description="Authority type (court/police/consumer/etc.)")
    department: Optional[str] = Field(None, description="Department name")
    sub_department: Optional[str] = Field(None, description="Sub-department name")
    state: str = Field(..., description="State")
    district: str = Field(..., description="District")
    city: Optional[str] = Field(None, description="City")
    address: Optional[str] = Field(None, description="Full address (English)")
    address_tamil: Optional[str] = Field(None, description="Full address (Tamil)")
    pincode: Optional[str] = Field(None, description="PIN code", pattern="^[0-9]{6}$")
    phone: Optional[str] = Field(None, description="Phone number")
    email: Optional[str] = Field(None, description="Email address")
    website: Optional[str] = Field(None, description="Website URL")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude")
    operating_hours: Optional[str] = Field(None, description="Operating hours (English)")
    operating_hours_tamil: Optional[str] = Field(None, description="Operating hours (Tamil)")
    jurisdiction: Optional[str] = Field(None, description="Jurisdiction description (English)")
    jurisdiction_tamil: Optional[str] = Field(None, description="Jurisdiction description (Tamil)")
    description: Optional[str] = Field(None, description="Description (English)")
    description_tamil: Optional[str] = Field(None, description="Description (Tamil)")
    is_active: bool = Field(True, description="Whether authority is active")
    verified: bool = Field(False, description="Whether authority is verified")
    source: Optional[str] = Field(None, description="Data source")
    extra_data: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class AuthorityCreate(AuthorityBase):
    """Schema for creating authority"""
    pass


class AuthorityUpdate(BaseModel):
    """Schema for updating authority (all fields optional)"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    name_tamil: Optional[str] = Field(None, max_length=255)
    type: Optional[str] = Field(None)
    department: Optional[str] = Field(None)
    sub_department: Optional[str] = Field(None)
    state: Optional[str] = Field(None)
    district: Optional[str] = Field(None)
    city: Optional[str] = Field(None)
    address: Optional[str] = Field(None)
    address_tamil: Optional[str] = Field(None)
    pincode: Optional[str] = Field(None, pattern="^[0-9]{6}$")
    phone: Optional[str] = Field(None)
    email: Optional[str] = Field(None)
    website: Optional[str] = Field(None)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    operating_hours: Optional[str] = Field(None)
    operating_hours_tamil: Optional[str] = Field(None)
    jurisdiction: Optional[str] = Field(None)
    jurisdiction_tamil: Optional[str] = Field(None)
    description: Optional[str] = Field(None)
    description_tamil: Optional[str] = Field(None)
    is_active: Optional[bool] = Field(None)
    verified: Optional[bool] = Field(None)
    source: Optional[str] = Field(None)
    extra_data: Optional[Dict[str, Any]] = Field(None)


class AuthorityResponse(AuthorityBase):
    """Schema for authority response"""
    id: UUID
    created_at: datetime
    updated_at: datetime
    distance_km: Optional[float] = Field(None, description="Distance from search point (if applicable)")
    
    model_config = ConfigDict(from_attributes=True)


Authority = AuthorityResponse


class AuthoritySearchRequest(BaseModel):
    """Schema for authority search request"""
    query: Optional[str] = Field(None, description="Search query (supports Tamil/English)")
    state: Optional[str] = Field(None, description="State filter")
    district: Optional[str] = Field(None, description="District filter")
    authority_type: Optional[str] = Field(None, description="Authority type filter")
    department: Optional[str] = Field(None, description="Department filter")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude for nearby search")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude for nearby search")
    radius_km: Optional[float] = Field(10, ge=1, le=100, description="Search radius in km")
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)
    sort_by_distance: bool = Field(False, description="Sort by distance (requires lat/lng)")


class AuthoritySearchResponse(BaseModel):
    """Schema for authority search response"""
    authorities: List[AuthorityResponse]
    total: int
    limit: int
    offset: int
    query: Optional[str] = None
    filters: Dict[str, Any] = {}


class AuthorityBulkImportRequest(BaseModel):
    """Schema for bulk import request"""
    authorities: List[AuthorityCreate]
    skip_duplicates: bool = Field(True, description="Skip if authority with same name+district exists")
    update_existing: bool = Field(False, description="Update if authority already exists")


class AuthorityBulkImportResponse(BaseModel):
    """Schema for bulk import response"""
    total: int
    created: int
    updated: int
    skipped: int
    errors: List[Dict[str, Any]] = []


class DistrictAuthoritiesResponse(BaseModel):
    """Schema for district-wise authorities"""
    state: str
    district: str
    total_authorities: int
    authorities: List[AuthorityResponse]
    by_type: Dict[str, int]
    by_department: Dict[str, int]


class AuthorityStatsResponse(BaseModel):
    """Schema for authority statistics"""
    total: int
    by_state: Dict[str, int]
    by_type: Dict[str, int]
    by_department: Dict[str, int]
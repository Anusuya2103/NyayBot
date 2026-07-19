from sqlalchemy import Column, String, Text, Float, Index, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry
from sqlalchemy.sql import expression

from app.database.base import BaseModel

class Authority(BaseModel):
    """
    Government authority model with PostGIS support.
    
    Features:
      - PostGIS geometry for spatial queries
      - pg_trgm for fuzzy search
      - Tamil/English support
      - Department categorization
      - GPS coordinates
    """
    __tablename__ = "authorities"
    
    # Basic info
    name = Column(String(255), nullable=False, index=True)
    name_tamil = Column(String(255), nullable=True, comment="Tamil translation of name")
    type = Column(String(50), nullable=False, index=True)
    department = Column(String(255), nullable=True, index=True)
    sub_department = Column(String(255), nullable=True)
    
    # Location
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    city = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    address_tamil = Column(Text, nullable=True, comment="Tamil translation of address")
    pincode = Column(String(10), nullable=True, index=True)
    
    # Contact
    phone = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    website = Column(String(255), nullable=True)
    
    # GPS coordinates (legacy)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    
    # PostGIS geometry column (SRID 4326 = WGS84 GPS)
    # This enables fast spatial queries
    location = Column(
        Geometry(geometry_type='POINT', srid=4326),
        nullable=True,
        comment="PostGIS point geometry for spatial queries"
    )
    
    # Additional info
    operating_hours = Column(Text, nullable=True)
    operating_hours_tamil = Column(Text, nullable=True)
    jurisdiction = Column(Text, nullable=True)
    jurisdiction_tamil = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    description_tamil = Column(Text, nullable=True)
    
    # Metadata
    extra_data = Column(JSON, default={})
    is_active = Column(Boolean, default=True, index=True)
    verified = Column(Boolean, default=False, index=True)
    source = Column(String(100), nullable=True, comment="Data source")
    
    __table_args__ = (
        # Composite indexes for common queries
        Index("ix_authorities_state_district", "state", "district"),
        Index("ix_authorities_type_state", "type", "state"),
        Index("ix_authorities_department_state", "department", "state"),
        Index("ix_authorities_state_district_type", "state", "district", "type"),
        
        # PostGIS spatial index (critical for nearest authority search)
        Index(
            "ix_authorities_location",
            "location",
            postgresql_using="gist"
        ),
        
        # pg_trgm indexes for fuzzy search
        Index(
            "ix_authorities_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"}
        ),
        Index(
            "ix_authorities_name_tamil_trgm",
            "name_tamil",
            postgresql_using="gin",
            postgresql_ops={"name_tamil": "gin_trgm_ops"}
        ),
        Index(
            "ix_authorities_address_trgm",
            "address",
            postgresql_using="gin",
            postgresql_ops={"address": "gin_trgm_ops"}
        ),
    )

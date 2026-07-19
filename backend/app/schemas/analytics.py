from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime

class EventType(str):
    CHAT_MESSAGE = "chat_message"
    VOICE_INPUT = "voice_input"
    DOCUMENT_UPLOAD = "document_upload"
    DOCUMENT_VIEW = "document_view"
    COMPLAINT_CREATE = "complaint_create"
    COMPLAINT_EXPORT = "complaint_export"
    SEARCH = "search"
    LOGIN = "login"
    LOGOUT = "logout"
    SIGNUP = "signup"
    FEEDBACK = "feedback"
    BOOKMARK = "bookmark"
    ERROR = "error"

class AnalyticsBase(BaseModel):
    """Base analytics schema"""
    event_type: str
    event_data: Dict[str, Any] = {}
    session_id: Optional[UUID] = None
    response_time_ms: Optional[int] = None
    api_endpoint: Optional[str] = None
    status_code: Optional[int] = None

class AnalyticsCreate(AnalyticsBase):
    """Schema for creating analytics"""
    pass

class AnalyticsResponse(AnalyticsBase):
    """Schema for analytics response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: Optional[UUID] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    device_type: Optional[str] = None
    browser: Optional[str] = None
    os: Optional[str] = None
    created_at: datetime

class DailyStatsResponse(BaseModel):
    """Schema for daily stats response"""
    model_config = ConfigDict(from_attributes=True)
    
    date: str
    total_users: int = 0
    active_users: int = 0
    new_users: int = 0
    total_messages: int = 0
    total_voice_inputs: int = 0
    total_documents_uploaded: int = 0
    total_complaints_created: int = 0
    total_searches: int = 0
    avg_response_time_ms: Optional[float] = None
    total_api_calls: int = 0
    error_count: int = 0
    total_tokens_used: int = 0
    avg_tokens_per_request: Optional[float] = None

class LLMUsageResponse(BaseModel):
    """Schema for LLM usage response"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    user_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost: Optional[float] = None
    currency: str = "USD"
    latency_ms: Optional[int] = None
    status: Optional[str] = None
    intent: Optional[str] = None
    language: Optional[str] = None
    created_at: datetime

class AnalyticsSummary(BaseModel):
    """Schema for analytics summary"""
    total_users: int
    active_users_today: int
    total_messages: int
    total_documents: int
    total_complaints: int
    avg_response_time: float
    popular_intents: List[Dict[str, Any]]
    usage_by_day: List[Dict[str, Any]]
    top_users: List[Dict[str, Any]]
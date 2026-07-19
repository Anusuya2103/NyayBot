"""
Analytics middleware for automatic event tracking.

Tracks:
  - Chat messages
  - Voice usage
  - Document uploads
  - Searches
  - Errors
  - Latency
  - User agents
  - IP addresses
"""

from __future__ import annotations

import logging
import time
from typing import Optional, Dict, Any
from uuid import UUID

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.config import get_settings
from app.models.analytics import EventType

logger = logging.getLogger(__name__)


class AnalyticsMiddleware(BaseHTTPMiddleware):
    """
    Middleware to track API usage analytics.
    
    Automatically tracks:
      - All API requests (latency, status code, endpoint)
      - Errors (4xx, 5xx)
      - User agents and IP addresses
    """
    
    def __init__(self, app, analytics_service=None):
        super().__init__(app)
        self.settings = get_settings()
        self.analytics_service = analytics_service
        self._enabled = self.settings.ANALYTICS_ENABLED
    
    async def dispatch(self, request: Request, call_next):
        """Process request and track analytics."""
        if not self._enabled:
            return await call_next(request)
        
        # Skip analytics for health checks and docs
        if request.url.path in ["/health", "/health/readiness", "/health/liveness", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Track request start time
        start_time = time.monotonic()
        
        # Get request metadata
        ip_address = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")
        device_type = self._detect_device_type(user_agent)
        browser = self._detect_browser(user_agent)
        os = self._detect_os(user_agent)
        
        # Get user ID if authenticated
        user_id = getattr(request.state, "user_id", None)
        
        # Process request
        response: Response = await call_next(request)
        
        # Calculate latency
        latency_ms = int((time.monotonic() - start_time) * 1000)
        
        # Track event
        try:
            await self._track_request(
                user_id=user_id,
                endpoint=request.url.path,
                method=request.method,
                status_code=response.status_code,
                latency_ms=latency_ms,
                ip_address=ip_address,
                user_agent=user_agent,
                device_type=device_type,
                browser=browser,
                os=os,
            )
        except Exception as e:
            logger.error(f"Failed to track analytics: {e}")
        
        return response
    
    async def _track_request(
        self,
        user_id: Optional[UUID],
        endpoint: str,
        method: str,
        status_code: int,
        latency_ms: int,
        ip_address: str,
        user_agent: str,
        device_type: str,
        browser: str,
        os: str,
    ) -> None:
        """Track API request event."""
        if not self.analytics_service:
            return
        
        # Determine event type based on endpoint
        event_type = self._get_event_type(endpoint, method, status_code)
        
        # Build event data
        event_data = {
            "endpoint": endpoint,
            "method": method,
            "status_code": status_code,
            "latency_ms": latency_ms,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "device_type": device_type,
            "browser": browser,
            "os": os,
        }
        
        # Track error events
        if status_code >= 400:
            event_data["error"] = True
            if status_code >= 500:
                event_data["error_type"] = "server_error"
            else:
                event_data["error_type"] = "client_error"
        
        # Track event
        await self.analytics_service.track_event(
            event_type=event_type,
            user_id=user_id,
            event_data=event_data,
            response_time_ms=latency_ms,
            api_endpoint=endpoint,
            status_code=status_code,
        )
    
    def _get_event_type(self, endpoint: str, method: str, status_code: int) -> EventType:
        """Determine event type from endpoint and method."""
        # Error tracking
        if status_code >= 400:
            return EventType.ERROR
        
        # Chat events
        if "/chat" in endpoint:
            if method == "POST":
                return EventType.CHAT_MESSAGE
            return EventType.CHAT_MESSAGE
        
        # Voice events
        if "/voice" in endpoint:
            return EventType.VOICE_INPUT
        
        # Document events
        if "/documents" in endpoint:
            if method == "POST":
                return EventType.DOCUMENT_UPLOAD
            return EventType.DOCUMENT_VIEW
        
        # Complaint events
        if "/complaints" in endpoint:
            if method == "POST":
                return EventType.COMPLAINT_CREATE
            return EventType.COMPLAINT_CREATE
        
        # Search events
        if "/search" in endpoint:
            return EventType.SEARCH
        
        # Auth events
        if "/auth/login" in endpoint:
            return EventType.LOGIN
        if "/auth/logout" in endpoint:
            return EventType.LOGOUT
        if "/auth/register" in endpoint or "/auth/signup" in endpoint:
            return EventType.SIGNUP
        
        # Default
        return EventType.CHAT_MESSAGE
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        # Check X-Forwarded-For header (for proxies/load balancers)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        # Check X-Real-IP header
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fall back to direct client IP
        return request.client.host if request.client else "unknown"
    
    def _detect_device_type(self, user_agent: str) -> str:
        """Detect device type from user agent."""
        user_agent = user_agent.lower()
        if "mobile" in user_agent or "android" in user_agent or "iphone" in user_agent:
            return "mobile"
        elif "tablet" in user_agent or "ipad" in user_agent:
            return "tablet"
        return "desktop"
    
    def _detect_browser(self, user_agent: str) -> str:
        """Detect browser from user agent."""
        user_agent = user_agent.lower()
        if "chrome" in user_agent and "edg" not in user_agent:
            return "Chrome"
        elif "firefox" in user_agent:
            return "Firefox"
        elif "safari" in user_agent and "chrome" not in user_agent:
            return "Safari"
        elif "edg" in user_agent:
            return "Edge"
        elif "opera" in user_agent:
            return "Opera"
        return "Unknown"
    
    def _detect_os(self, user_agent: str) -> str:
        """Detect operating system from user agent."""
        user_agent = user_agent.lower()
        if "windows" in user_agent:
            return "Windows"
        elif "mac" in user_agent:
            return "macOS"
        elif "linux" in user_agent:
            return "Linux"
        elif "android" in user_agent:
            return "Android"
        elif "ios" in user_agent or "iphone" in user_agent or "ipad" in user_agent:
            return "iOS"
        return "Unknown"
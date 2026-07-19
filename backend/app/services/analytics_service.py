"""
Analytics service for tracking and aggregating user events.

Features:
  - Event tracking
  - Daily/Monthly active users
  - Popular intents
  - LLM usage statistics
  - Error tracking
  - Latency monitoring
  - Scheduled aggregation jobs
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID

from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.config import get_settings
from app.models.analytics import Analytics, DailyStats, LLMUsage, EventType

logger = logging.getLogger(__name__)


class AnalyticsService:
    """
    Service for tracking and querying analytics events.
    
    Features:
      - Event tracking with metadata
      - Daily/Monthly active users
      - Popular intents
      - LLM usage statistics
      - Error tracking
      - Latency monitoring
    """
    
    def __init__(self):
        self.settings = get_settings()
        self._enabled = self.settings.ANALYTICS_ENABLED
    
    async def track_event(
        self,
        event_type: EventType,
        user_id: Optional[UUID] = None,
        session_id: Optional[UUID] = None,
        event_data: Optional[Dict[str, Any]] = None,
        response_time_ms: Optional[int] = None,
        api_endpoint: Optional[str] = None,
        status_code: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_type: Optional[str] = None,
        browser: Optional[str] = None,
        os: Optional[str] = None,
    ) -> None:
        """
        Track an analytics event.
        
        Args:
            event_type: Type of event (from EventType enum)
            user_id: User ID (None for anonymous)
            session_id: Session ID
            event_data: Additional event data
            response_time_ms: Response time in milliseconds
            api_endpoint: API endpoint called
            status_code: HTTP status code
            ip_address: Client IP address
            user_agent: User agent string
            device_type: Device type (mobile, desktop, tablet)
            browser: Browser name
            os: Operating system
        """
        if not self._enabled:
            return
        
        try:
            from app.database.database import get_session
            
            async with get_session() as session:
                event = Analytics(
                    user_id=user_id,
                    event_type=event_type,
                    session_id=session_id,
                    event_data=event_data or {},
                    ip_address=ip_address,
                    user_agent=user_agent,
                    device_type=device_type,
                    browser=browser,
                    os=os,
                    response_time_ms=response_time_ms,
                    api_endpoint=api_endpoint,
                    status_code=status_code,
                )
                session.add(event)
                await session.commit()
                
                logger.debug(f"Tracked event: {event_type.value} for user {user_id}")
        
        except Exception as e:
            logger.error(f"Failed to track event: {e}")
    
    async def get_daily_active_users(
        self,
        start_date: date,
        end_date: date,
    ) -> List[Dict[str, Any]]:
        """
        Get daily active users.
        
        Returns:
            List of dicts with date and active_users count
        """
        try:
            from app.database.database import get_session
            
            async with get_session() as session:
                query = select(
                    func.date(Analytics.created_at).label('date'),
                    func.count(func.distinct(Analytics.user_id)).label('active_users')
                ).where(
                    and_(
                        Analytics.created_at >= start_date,
                        Analytics.created_at <= end_date + timedelta(days=1),
                        Analytics.user_id.isnot(None)
                    )
                ).group_by(
                    func.date(Analytics.created_at)
                ).order_by('date')
                
                result = await session.execute(query)
                rows = result.all()
                
                return [
                    {"date": row.date.isoformat(), "active_users": row.active_users}
                    for row in rows
                ]
        
        except Exception as e:
            logger.error(f"Failed to get daily active users: {e}")
            return []
    
    async def get_monthly_active_users(
        self,
        start_date: date,
        end_date: date,
    ) -> List[Dict[str, Any]]:
        """
        Get monthly active users.
        
        Returns:
            List of dicts with month and active_users count
        """
        try:
            from app.database.database import get_session
            
            async with get_session() as session:
                query = select(
                    func.to_char(Analytics.created_at, 'YYYY-MM').label('month'),
                    func.count(func.distinct(Analytics.user_id)).label('active_users')
                ).where(
                    and_(
                        Analytics.created_at >= start_date,
                        Analytics.created_at <= end_date + timedelta(days=30),
                        Analytics.user_id.isnot(None)
                    )
                ).group_by(
                    func.to_char(Analytics.created_at, 'YYYY-MM')
                ).order_by('month')
                
                result = await session.execute(query)
                rows = result.all()
                
                return [
                    {"month": row.month, "active_users": row.active_users}
                    for row in rows
                ]
        
        except Exception as e:
            logger.error(f"Failed to get monthly active users: {e}")
            return []
    
    async def get_popular_intents(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get most popular user intents.
        
        Returns:
            List of dicts with intent and count
        """
        try:
            from app.database.database import get_session
            
            async with get_session() as session:
                # Extract intent from event_data
                query = select(
                    Analytics.event_data['intent'].astext.label('intent'),
                    func.count().label('count')
                ).where(
                    and_(
                        Analytics.event_type == EventType.CHAT_MESSAGE,
                        Analytics.event_data['intent'].isnot(None)
                    )
                ).group_by(
                    Analytics.event_data['intent'].astext
                ).order_by(
                    desc('count')
                ).limit(limit)
                
                result = await session.execute(query)
                rows = result.all()
                
                return [
                    {"intent": row.intent, "count": row.count}
                    for row in rows
                ]
        
        except Exception as e:
            logger.error(f"Failed to get popular intents: {e}")
            return []
    
    async def get_llm_usage_stats(
        self,
        user_id: Optional[UUID] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        Get LLM usage statistics.
        
        Args:
            user_id: User ID (None for all users)
            days: Number of days to look back
        
        Returns:
            Dict with LLM usage stats
        """
        try:
            from app.database.database import get_session
            
            start_date = datetime.utcnow() - timedelta(days=days)
            
            async with get_session() as session:
                query = select(
                    LLMUsage.model,
                    func.count().label('request_count'),
                    func.sum(LLMUsage.total_tokens).label('total_tokens'),
                    func.avg(LLMUsage.latency_ms).label('avg_latency_ms'),
                    func.sum(LLMUsage.estimated_cost).label('total_cost'),
                ).where(
                    LLMUsage.created_at >= start_date
                )
                
                if user_id:
                    query = query.where(LLMUsage.user_id == user_id)
                
                query = query.group_by(LLMUsage.model)
                
                result = await session.execute(query)
                rows = result.all()
                
                stats = {
                    "total_requests": 0,
                    "total_tokens": 0,
                    "total_cost": 0.0,
                    "by_model": []
                }
                
                for row in rows:
                    stats["total_requests"] += row.request_count
                    stats["total_tokens"] += row.total_tokens or 0
                    stats["total_cost"] += row.total_cost or 0.0
                    stats["by_model"].append({
                        "model": row.model,
                        "requests": row.request_count,
                        "tokens": row.total_tokens,
                        "avg_latency_ms": row.avg_latency_ms,
                        "cost": row.total_cost,
                    })
                
                return stats
        
        except Exception as e:
            logger.error(f"Failed to get LLM usage stats: {e}")
            return {}
    
    async def get_error_stats(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get error statistics.
        
        Returns:
            Dict with error stats
        """
        try:
            from app.database.database import get_session
            
            start_date = datetime.utcnow() - timedelta(days=days)
            
            async with get_session() as session:
                # Total errors
                total_query = select(func.count()).where(
                    and_(
                        Analytics.event_type == EventType.ERROR,
                        Analytics.created_at >= start_date
                    )
                )
                total_errors = (await session.execute(total_query)).scalar()
                
                # Errors by endpoint
                endpoint_query = select(
                    Analytics.event_data['endpoint'].astext.label('endpoint'),
                    func.count().label('count')
                ).where(
                    and_(
                        Analytics.event_type == EventType.ERROR,
                        Analytics.created_at >= start_date
                    )
                ).group_by(
                    Analytics.event_data['endpoint'].astext
                ).order_by(
                    desc('count')
                ).limit(10)
                
                endpoint_result = await session.execute(endpoint_query)
                endpoint_rows = endpoint_result.all()
                
                # Errors by status code
                status_query = select(
                    Analytics.status_code,
                    func.count().label('count')
                ).where(
                    and_(
                        Analytics.event_type == EventType.ERROR,
                        Analytics.created_at >= start_date,
                        Analytics.status_code.isnot(None)
                    )
                ).group_by(
                    Analytics.status_code
                ).order_by(
                    desc('count')
                )
                
                status_result = await session.execute(status_query)
                status_rows = status_result.all()
                
                return {
                    "total_errors": total_errors or 0,
                    "by_endpoint": [
                        {"endpoint": row.endpoint, "count": row.count}
                        for row in endpoint_rows
                    ],
                    "by_status_code": [
                        {"status_code": row.status_code, "count": row.count}
                        for row in status_rows
                    ]
                }
        
        except Exception as e:
            logger.error(f"Failed to get error stats: {e}")
            return {}
    
    async def get_latency_stats(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get latency statistics.
        
        Returns:
            Dict with latency stats
        """
        try:
            from app.database.database import get_session
            
            start_date = datetime.utcnow() - timedelta(days=days)
            
            async with get_session() as session:
                query = select(
                    func.avg(Analytics.response_time_ms).label('avg_latency'),
                    func.min(Analytics.response_time_ms).label('min_latency'),
                    func.max(Analytics.response_time_ms).label('max_latency'),
                    func.percentile_cont(0.5).within_group(
                        Analytics.response_time_ms
                    ).label('p50'),
                    func.percentile_cont(0.95).within_group(
                        Analytics.response_time_ms
                    ).label('p95'),
                    func.percentile_cont(0.99).within_group(
                        Analytics.response_time_ms
                    ).label('p99'),
                ).where(
                    and_(
                        Analytics.response_time_ms.isnot(None),
                        Analytics.created_at >= start_date
                    )
                )
                
                result = await session.execute(query)
                row = result.first()
                
                if row:
                    return {
                        "avg_latency_ms": float(row.avg_latency) if row.avg_latency else 0,
                        "min_latency_ms": float(row.min_latency) if row.min_latency else 0,
                        "max_latency_ms": float(row.max_latency) if row.max_latency else 0,
                        "p50_ms": float(row.p50) if row.p50 else 0,
                        "p95_ms": float(row.p95) if row.p95 else 0,
                        "p99_ms": float(row.p99) if row.p99 else 0,
                    }
                
                return {}
        
        except Exception as e:
            logger.error(f"Failed to get latency stats: {e}")
            return {}
    
    async def aggregate_daily_stats(self, target_date: date) -> None:
        """
        Aggregate daily statistics for a given date.
        
        This should be run as a scheduled job (e.g., via Celery or cron).
        """
        try:
            from app.database.database import get_session
            
            start_date = datetime.combine(target_date, datetime.min.time())
            end_date = start_date + timedelta(days=1)
            
            async with get_session() as session:
                # Get events for the day
                query = select(
                    func.count(func.distinct(Analytics.user_id)).label('active_users'),
                    func.count().label('total_events'),
                    func.sum(
                        func.cast(Analytics.event_type == EventType.CHAT_MESSAGE, func.Integer)
                    ).label('total_messages'),
                    func.sum(
                        func.cast(Analytics.event_type == EventType.VOICE_INPUT, func.Integer)
                    ).label('total_voice_inputs'),
                    func.sum(
                        func.cast(Analytics.event_type == EventType.DOCUMENT_UPLOAD, func.Integer)
                    ).label('total_documents_uploaded'),
                    func.sum(
                        func.cast(Analytics.event_type == EventType.COMPLAINT_CREATE, func.Integer)
                    ).label('total_complaints_created'),
                    func.sum(
                        func.cast(Analytics.event_type == EventType.SEARCH, func.Integer)
                    ).label('total_searches'),
                    func.avg(Analytics.response_time_ms).label('avg_response_time_ms'),
                    func.sum(
                        func.cast(Analytics.status_code >= 400, func.Integer)
                    ).label('error_count'),
                ).where(
                    and_(
                        Analytics.created_at >= start_date,
                        Analytics.created_at < end_date
                    )
                )
                
                result = await session.execute(query)
                row = result.first()
                
                if row:
                    # Get new users (users created today)
                    from app.models.user import User
                    new_users_query = select(func.count()).where(
                        User.created_at >= start_date,
                        User.created_at < end_date
                    )
                    new_users = (await session.execute(new_users_query)).scalar()
                    
                    # Create or update daily stats
                    stats = DailyStats(
                        date=target_date.isoformat(),
                        total_users=row.active_users or 0,
                        active_users=row.active_users or 0,
                        new_users=new_users or 0,
                        total_messages=row.total_messages or 0,
                        total_voice_inputs=row.total_voice_inputs or 0,
                        total_documents_uploaded=row.total_documents_uploaded or 0,
                        total_complaints_created=row.total_complaints_created or 0,
                        total_searches=row.total_searches or 0,
                        avg_response_time_ms=float(row.avg_response_time_ms) if row.avg_response_time_ms else None,
                        total_api_calls=row.total_events or 0,
                        error_count=row.error_count or 0,
                    )
                    
                    session.add(stats)
                    await session.commit()
                    
                    logger.info(f"Aggregated daily stats for {target_date}")
        
        except Exception as e:
            logger.error(f"Failed to aggregate daily stats: {e}")
    
    async def get_dashboard_stats(self, days: int = 30) -> Dict[str, Any]:
        """
        Get comprehensive dashboard statistics.
        
        Returns:
            Dict with all dashboard stats
        """
        try:
            end_date = date.today()
            start_date = end_date - timedelta(days=days)
            
            # Get daily active users
            daily_active = await self.get_daily_active_users(start_date, end_date)
            
            # Get monthly active users
            monthly_active = await self.get_monthly_active_users(
                start_date - timedelta(days=30),
                end_date
            )
            
            # Get popular intents
            popular_intents = await self.get_popular_intents(limit=10)
            
            # Get LLM usage
            llm_usage = await self.get_llm_usage_stats(days=days)
            
            # Get error stats
            error_stats = await self.get_error_stats(days=days)
            
            # Get latency stats
            latency_stats = await self.get_latency_stats(days=days)
            
            # Calculate totals
            total_messages = sum(day.get("total_messages", 0) for day in daily_active)
            total_voice = sum(day.get("total_voice_inputs", 0) for day in daily_active)
            total_documents = sum(day.get("total_documents_uploaded", 0) for day in daily_active)
            
            return {
                "period_days": days,
                "daily_active_users": daily_active,
                "monthly_active_users": monthly_active,
                "total_messages": total_messages,
                "total_voice_inputs": total_voice,
                "total_documents_uploaded": total_documents,
                "popular_intents": popular_intents,
                "llm_usage": llm_usage,
                "error_stats": error_stats,
                "latency_stats": latency_stats,
            }
        
        except Exception as e:
            logger.error(f"Failed to get dashboard stats: {e}")
            return {}
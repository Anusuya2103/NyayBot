from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import logging
from datetime import date, timedelta, datetime

from app.auth.dependencies import get_current_user, get_current_admin_user
from app.database.database import get_session
from app.models.user import User
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.analytics import (
    AnalyticsResponse, DailyStatsResponse, LLMUsageResponse,
    AnalyticsSummary
)
from app.services.analytics_service import AnalyticsService
from app.tasks.analytics_tasks import AnalyticsTasks

router = APIRouter(prefix="/analytics", tags=["analytics"])
logger = logging.getLogger(__name__)

@router.post("/track")
async def track_event(
    event_type: str,
    session_id: Optional[str] = None,
    response_time_ms: Optional[int] = None,
    api_endpoint: Optional[str] = None,
    status_code: Optional[int] = None,
    event_data: dict = {},
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Track an analytics event"""
    analytics_repo = AnalyticsRepository(session)
    
    from app.models.analytics import EventType
    try:
        event = EventType(event_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid event type: {event_type}"
        )
    
    await analytics_repo.track_event(
        event_type=event,
        user_id=current_user.id,
        session_id=session_id,
        response_time_ms=response_time_ms,
        api_endpoint=api_endpoint,
        status_code=status_code,
        event_data=event_data
    )
    
    return {"status": "tracked"}

@router.get("/events", response_model=List[AnalyticsResponse])
async def get_events(
    limit: int = 100,
    offset: int = 0,
    event_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get user's analytics events"""
    analytics_repo = AnalyticsRepository(session)
    
    from app.models.analytics import EventType
    evt_type = EventType(event_type) if event_type else None
    
    events, total = await analytics_repo.get_user_events(
        user_id=current_user.id,
        event_type=evt_type,
        limit=limit,
        offset=offset
    )
    
    return [AnalyticsResponse.model_validate(e) for e in events]

@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get analytics summary for current user"""
    analytics_repo = AnalyticsRepository(session)
    
    # Get user's events
    events, _ = await analytics_repo.get_user_events(
        user_id=current_user.id,
        limit=1000
    )
    
    # Calculate summary
    total_messages = sum(1 for e in events if e.event_type.value == "chat_message")
    total_documents = sum(1 for e in events if e.event_type.value == "document_upload")
    total_complaints = sum(1 for e in events if e.event_type.value == "complaint_create")
    
    avg_response_time = sum(e.response_time_ms for e in events if e.response_time_ms) / len(events) if events else 0
    
    # Get popular intents
    popular_intents = await analytics_repo.get_popular_intents(limit=10)
    
    # Get usage by day
    from datetime import timedelta
    start_date = (date.today() - timedelta(days=days)).isoformat()
    end_date = date.today().isoformat()
    daily_stats = await analytics_repo.get_daily_stats(start_date, end_date)
    usage_by_day = [
        {
            "date": stat.date,
            "messages": stat.total_messages,
            "documents": stat.total_documents_uploaded
        }
        for stat in daily_stats
    ]
    
    return AnalyticsSummary(
        total_users=1,  # Current user only
        active_users_today=1,
        total_messages=total_messages,
        total_documents=total_documents,
        total_complaints=total_complaints,
        avg_response_time=avg_response_time,
        popular_intents=popular_intents,
        usage_by_day=usage_by_day,
        top_users=[]
    )

@router.get("/llm/usage", response_model=dict)
async def get_llm_usage(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get LLM usage statistics"""
    analytics_repo = AnalyticsRepository(session)
    stats = await analytics_repo.get_llm_usage_stats(
        user_id=current_user.id,
        days=days
    )
    
    return stats

# Admin endpoints
@router.get("/admin/daily-stats", response_model=List[DailyStatsResponse])
async def get_daily_stats(
    start_date: str,
    end_date: str,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Get daily stats (admin only)"""
    analytics_repo = AnalyticsRepository(session)
    stats = await analytics_repo.get_daily_stats(start_date, end_date)
    
    return [DailyStatsResponse.model_validate(s) for s in stats]

@router.get("/admin/feedback-stats")
async def get_feedback_stats(
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Get feedback statistics (admin only)"""
    analytics_repo = AnalyticsRepository(session)
    
    # Get all feedback stats
    from app.models.feedback import Feedback
    from sqlalchemy import select, func
    
    query = select(
        Feedback.feedback_type,
        func.count().label('count')
    ).group_by(Feedback.feedback_type)
    
    result = await session.execute(query)
    stats = {row.feedback_type.value: row.count for row in result.all()}
    
    return stats

@router.get("/admin/llm-usage", response_model=List[LLMUsageResponse])
async def get_all_llm_usage(
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """Get all LLM usage (admin only)"""
    from app.models.analytics import LLMUsage
    from sqlalchemy import select
    
    query = select(LLMUsage).order_by(LLMUsage.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(query)
    usages = result.scalars().all()
    
    return [LLMUsageResponse.model_validate(u) for u in usages]


# ── Dashboard endpoints ─────────────────────────────────────────────

@router.get("/dashboard")
async def get_dashboard(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Get comprehensive dashboard statistics for current user.
    
    Returns:
        - Daily active users
        - Monthly active users
        - Total messages, voice inputs, documents
        - Popular intents
        - LLM usage
        - Error stats
        - Latency stats
    """
    analytics_service = AnalyticsService()
    stats = await analytics_service.get_dashboard_stats(days=days)
    
    return stats


@router.get("/admin/dashboard")
async def get_admin_dashboard(
    days: int = 30,
    current_user: User = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_session)
):
    """
    Get comprehensive dashboard statistics (admin view).
    
    Returns:
        - All user statistics
        - System-wide metrics
        - Error breakdown
        - Performance metrics
    """
    analytics_service = AnalyticsService()
    stats = await analytics_service.get_dashboard_stats(days=days)
    
    # Add admin-specific stats
    analytics_repo = AnalyticsRepository(session)
    
    # Get total users
    from app.models.user import User
    from sqlalchemy import select, func
    total_users_query = select(func.count()).select_from(User)
    total_users = (await session.execute(total_users_query)).scalar()
    stats["total_users"] = total_users or 0
    
    # Get top users by activity
    top_users_query = select(
        Analytics.user_id,
        func.count().label('event_count')
    ).where(
        Analytics.user_id.isnot(None)
    ).group_by(
        Analytics.user_id
    ).order_by(
        func.count().desc()
    ).limit(10)
    
    top_users_result = await session.execute(top_users_query)
    top_users = [
        {"user_id": str(row.user_id), "event_count": row.event_count}
        for row in top_users_result.all()
    ]
    stats["top_users"] = top_users
    
    return stats


# ── Scheduled job endpoints (admin only) ───────────────────────────

@router.post("/admin/jobs/aggregate-daily")
async def trigger_daily_aggregation(
    target_date: Optional[str] = None,
    current_user: User = Depends(get_current_admin_user),
):
    """
    Trigger daily stats aggregation (admin only).
    
    Args:
        target_date: Date to aggregate (YYYY-MM-DD), defaults to yesterday
    """
    tasks = AnalyticsTasks()
    
    if target_date:
        try:
            target = datetime.strptime(target_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date format. Use YYYY-MM-DD"
            )
    else:
        target = None
    
    result = await tasks.aggregate_daily_stats(target)
    return result


@router.post("/admin/jobs/aggregate-monthly")
async def trigger_monthly_aggregation(
    year: int,
    month: int,
    current_user: User = Depends(get_current_admin_user),
):
    """
    Trigger monthly stats aggregation (admin only).
    
    Args:
        year: Year
        month: Month (1-12)
    """
    tasks = AnalyticsTasks()
    result = await tasks.aggregate_monthly_stats(year, month)
    return result


@router.post("/admin/jobs/cleanup")
async def trigger_cleanup(
    retention_days: Optional[int] = None,
    current_user: User = Depends(get_current_admin_user),
):
    """
    Trigger cleanup of old analytics events (admin only).
    
    Args:
        retention_days: Number of days to retain (defaults to settings)
    """
    tasks = AnalyticsTasks()
    result = await tasks.cleanup_old_events(retention_days)
    return result


@router.post("/admin/jobs/run-all")
async def trigger_all_jobs(
    current_user: User = Depends(get_current_admin_user),
):
    """
    Trigger all analytics jobs (admin only).
    
    Runs:
        - Daily aggregation
        - Cleanup old events
        - LLM usage aggregation
    """
    tasks = AnalyticsTasks()
    result = await tasks.run_all_jobs()
    return result

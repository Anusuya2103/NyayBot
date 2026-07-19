from typing import List, Optional, Tuple
from uuid import UUID
from datetime import datetime, date
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analytics import Analytics, DailyStats, LLMUsage, EventType
from app.repositories.base import BaseRepository

class AnalyticsRepository(BaseRepository[Analytics]):
    """Repository for analytics operations"""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Analytics, session)
    
    async def track_event(
        self,
        event_type: EventType,
        user_id: Optional[UUID] = None,
        **kwargs
    ) -> Analytics:
        """Track an analytics event"""
        analytics = Analytics(
            user_id=user_id,
            event_type=event_type,
            **kwargs
        )
        self.session.add(analytics)
        await self.session.flush()
        await self.session.refresh(analytics)
        return analytics
    
    async def get_user_events(
        self,
        user_id: UUID,
        event_type: Optional[EventType] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Tuple[List[Analytics], int]:
        """Get user's events with pagination"""
        query = select(Analytics).where(Analytics.user_id == user_id)
        
        if event_type:
            query = query.where(Analytics.event_type == event_type)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar()
        
        # Get paginated results
        query = query.order_by(desc(Analytics.created_at)).limit(limit).offset(offset)
        result = await self.session.execute(query)
        events = result.scalars().all()
        
        return list(events), total or 0
    
    async def get_daily_stats(self, start_date: str, end_date: str) -> List[DailyStats]:
        """Get daily stats for a date range"""
        query = select(DailyStats).where(
            and_(
                DailyStats.date >= start_date,
                DailyStats.date <= end_date
            )
        ).order_by(DailyStats.date)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_or_create_daily_stats(self, stats_date: str) -> DailyStats:
        """Get or create daily stats for a date"""
        query = select(DailyStats).where(DailyStats.date == stats_date)
        result = await self.session.execute(query)
        stats = result.scalar_one_or_none()
        
        if not stats:
            stats = DailyStats(date=stats_date)
            self.session.add(stats)
            await self.session.flush()
            await self.session.refresh(stats)
        
        return stats
    
    async def update_daily_stats(self, stats_date: str, **kwargs):
        """Update daily stats"""
        stats = await self.get_or_create_daily_stats(stats_date)
        
        for key, value in kwargs.items():
            if hasattr(stats, key):
                current = getattr(stats, key) or 0
                setattr(stats, key, current + value)
        
        await self.session.flush()
        return stats
    
    async def track_llm_usage(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        user_id: Optional[UUID] = None,
        session_id: Optional[UUID] = None,
        **kwargs
    ) -> LLMUsage:
        """Track LLM usage"""
        total_tokens = prompt_tokens + completion_tokens
        
        # Estimate cost (simplified - adjust based on actual pricing)
        cost_per_1k_tokens = 0.001  # $0.001 per 1K tokens (example)
        estimated_cost = (total_tokens / 1000) * cost_per_1k_tokens
        
        usage = LLMUsage(
            user_id=user_id,
            session_id=session_id,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost=estimated_cost,
            **kwargs
        )
        self.session.add(usage)
        await self.session.flush()
        await self.session.refresh(usage)
        
        # Update daily stats
        today = date.today().isoformat()
        await self.update_daily_stats(
            today,
            total_tokens_used=total_tokens,
            total_api_calls=1
        )
        
        return usage
    
    async def get_llm_usage_stats(
        self,
        user_id: Optional[UUID] = None,
        days: int = 30
    ) -> dict:
        """Get LLM usage statistics"""
        from datetime import timedelta
        start_date = date.today() - timedelta(days=days)
        
        query = select(LLMUsage)
        if user_id:
            query = query.where(LLMUsage.user_id == user_id)
        
        result = await self.session.execute(query)
        usages = result.scalars().all()
        
        total_tokens = sum(u.total_tokens for u in usages)
        total_cost = sum(u.estimated_cost for u in usages if u.estimated_cost)
        
        return {
            "total_requests": len(usages),
            "total_tokens": total_tokens,
            "total_cost": total_cost,
            "avg_tokens_per_request": total_tokens / len(usages) if usages else 0
        }
    
    async def get_popular_intents(self, limit: int = 10) -> List[dict]:
        """Get most popular intents"""
        # This would require joining with chat messages or storing intent in analytics
        # Simplified version - can be enhanced based on actual data structure
        query = select(
            Analytics.event_data['intent'].label('intent'),
            func.count().label('count')
        ).where(
            Analytics.event_type == EventType.CHAT_MESSAGE
        ).group_by(
            'intent'
        ).order_by(
            desc('count')
        ).limit(limit)
        
        result = await self.session.execute(query)
        return [{"intent": row.intent, "count": row.count} for row in result.all()]
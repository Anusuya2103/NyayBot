"""
Scheduled analytics aggregation jobs.

Jobs:
  - Daily stats aggregation
  - Monthly stats aggregation
  - Data retention cleanup
  - LLM usage aggregation
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Optional

from app.config.config import get_settings
from app.services.analytics_service import AnalyticsService

logger = logging.getLogger(__name__)


class AnalyticsTasks:
    """
    Scheduled tasks for analytics aggregation.
    
    Run these tasks via:
      - Celery beat
      - APScheduler
      - Cron jobs
      - Manual API trigger
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.analytics_service = AnalyticsService()
        self._enabled = self.settings.ANALYTICS_AGGREGATION_ENABLED
    
    async def aggregate_daily_stats(self, target_date: Optional[date] = None) -> dict:
        """
        Aggregate daily statistics.
        
        Args:
            target_date: Date to aggregate (defaults to yesterday)
        
        Returns:
            Aggregation result
        """
        if not self._enabled:
            return {"status": "disabled"}
        
        if target_date is None:
            target_date = date.today() - timedelta(days=1)
        
        try:
            await self.analytics_service.aggregate_daily_stats(target_date)
            return {
                "status": "success",
                "date": target_date.isoformat(),
                "message": f"Daily stats aggregated for {target_date}"
            }
        except Exception as e:
            logger.error(f"Failed to aggregate daily stats: {e}")
            return {
                "status": "error",
                "date": target_date.isoformat(),
                "error": str(e)
            }
    
    async def aggregate_monthly_stats(self, year: int, month: int) -> dict:
        """
        Aggregate monthly statistics.
        
        Args:
            year: Year
            month: Month (1-12)
        
        Returns:
            Aggregation result
        """
        if not self._enabled:
            return {"status": "disabled"}
        
        try:
            # TODO: Implement monthly aggregation
            # For now, just aggregate daily stats for the month
            from calendar import monthrange
            
            days_in_month = monthrange(year, month)[1]
            results = []
            
            for day in range(1, days_in_month + 1):
                target_date = date(year, month, day)
                result = await self.aggregate_daily_stats(target_date)
                results.append(result)
            
            return {
                "status": "success",
                "year": year,
                "month": month,
                "days_aggregated": len(results),
                "results": results
            }
        
        except Exception as e:
            logger.error(f"Failed to aggregate monthly stats: {e}")
            return {
                "status": "error",
                "year": year,
                "month": month,
                "error": str(e)
            }
    
    async def cleanup_old_events(self, retention_days: Optional[int] = None) -> dict:
        """
        Clean up old analytics events.
        
        Args:
            retention_days: Number of days to retain (defaults to settings)
        
        Returns:
            Cleanup result
        """
        if not self._enabled:
            return {"status": "disabled"}
        
        if retention_days is None:
            retention_days = self.settings.ANALYTICS_RETENTION_DAYS
        
        try:
            from app.database.database import get_session
            from app.models.analytics import Analytics
            from sqlalchemy import delete, func
            
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
            
            async with get_session() as session:
                # Delete old events
                stmt = delete(Analytics).where(
                    Analytics.created_at < cutoff_date
                )
                result = await session.execute(stmt)
                await session.commit()
                
                deleted_count = result.rowcount
                
                return {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "cutoff_date": cutoff_date.isoformat(),
                    "retention_days": retention_days
                }
        
        except Exception as e:
            logger.error(f"Failed to cleanup old events: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    async def aggregate_llm_usage(self, days: int = 1) -> dict:
        """
        Aggregate LLM usage statistics.
        
        Args:
            days: Number of days to aggregate
        
        Returns:
            Aggregation result
        """
        if not self._enabled:
            return {"status": "disabled"}
        
        try:
            from app.database.database import get_session
            from app.models.analytics import LLMUsage
            from sqlalchemy import select, func
            
            start_date = datetime.utcnow() - timedelta(days=days)
            
            async with get_session() as session:
                # Aggregate LLM usage
                query = select(
                    LLMUsage.model,
                    func.count().label('request_count'),
                    func.sum(LLMUsage.total_tokens).label('total_tokens'),
                    func.avg(LLMUsage.latency_ms).label('avg_latency_ms'),
                    func.sum(LLMUsage.estimated_cost).label('total_cost'),
                ).where(
                    LLMUsage.created_at >= start_date
                ).group_by(
                    LLMUsage.model
                )
                
                result = await session.execute(query)
                rows = result.all()
                
                stats = {
                    "status": "success",
                    "period_days": days,
                    "models": []
                }
                
                for row in rows:
                    stats["models"].append({
                        "model": row.model,
                        "requests": row.request_count,
                        "tokens": row.total_tokens,
                        "avg_latency_ms": row.avg_latency_ms,
                        "cost": row.total_cost,
                    })
                
                return stats
        
        except Exception as e:
            logger.error(f"Failed to aggregate LLM usage: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    async def run_all_jobs(self) -> dict:
        """
        Run all analytics jobs.
        
        Returns:
            Results from all jobs
        """
        if not self._enabled:
            return {"status": "disabled"}
        
        results = {}
        
        # Daily aggregation
        results["daily_stats"] = await self.aggregate_daily_stats()
        
        # Cleanup old events
        results["cleanup"] = await self.cleanup_old_events()
        
        # LLM usage aggregation
        results["llm_usage"] = await self.aggregate_llm_usage(days=1)
        
        return {
            "status": "completed",
            "timestamp": datetime.utcnow().isoformat(),
            "results": results
        }
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import settings
from app.db import get_last_scrape_time, insert_articles, record_scrape_run
from app.scrapers.bse_scraper import fetch_bse_announcements
from app.scrapers.market_data import get_market_quotes
from app.scrapers.rss_scraper import fetch_rss_feeds_by_source

logger = logging.getLogger(__name__)

_scrape_lock = asyncio.Lock()
_scheduler: Optional[AsyncIOScheduler] = None
_state: dict[str, Any] = {
    "last_run_at": None,
    "next_run_at": None,
    "is_running": False,
}


async def run_all_scrapers(since: Optional[str] = None) -> dict[str, Any]:
    if _scrape_lock.locked():
        return {"status": "already_running"}

    since_dt: Optional[datetime] = None
    if since:
        try:
            since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
        except ValueError:
            since_dt = None

    async with _scrape_lock:
        _state["is_running"] = True
        summary: dict[str, Any] = {}
        try:
            rss_results = await fetch_rss_feeds_by_source()
            for source, payload in rss_results.items():
                added = insert_articles(payload["articles"])
                errors = payload["errors"]
                status = "ok" if not errors or payload["articles"] else "error"
                record_scrape_run(
                    source=source,
                    status=status,
                    items_added=added,
                    error_message="; ".join(errors),
                )
                summary[source] = {"status": status, "added": added, "errors": errors}

            try:
                bse_items = await fetch_bse_announcements(since_dt=since_dt)
                bse_added = insert_articles(bse_items)
                record_scrape_run(source="BSE", status="ok", items_added=bse_added)
                summary["BSE"] = {"status": "ok", "added": bse_added, "errors": []}
            except Exception as exc:
                logger.warning("BSE scrape failed: %s", exc)
                record_scrape_run(source="BSE", status="error", items_added=0, error_message=str(exc))
                summary["BSE"] = {"status": "error", "added": 0, "errors": [str(exc)]}

            try:
                await get_market_quotes(force=True)
            except Exception as exc:
                logger.warning("Market ticker refresh failed: %s", exc)

            now = datetime.now(timezone.utc)
            _state["last_run_at"] = now.isoformat()
            _state["next_run_at"] = (
                now + timedelta(minutes=settings.scrape_interval_minutes)
            ).isoformat()
            return summary
        finally:
            _state["is_running"] = False


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return

    now = datetime.now(timezone.utc)
    last_db_run = get_last_scrape_time()
    interval = timedelta(minutes=settings.scrape_interval_minutes)
    is_fresh = last_db_run is not None and (now - last_db_run) < interval

    _scheduler = AsyncIOScheduler(timezone=timezone.utc)
    if is_fresh and last_db_run is not None:
        next_run = last_db_run + interval
        _state["last_run_at"] = last_db_run.isoformat()
        _state["next_run_at"] = next_run.isoformat()
        _scheduler.add_job(
            run_all_scrapers,
            trigger=IntervalTrigger(minutes=settings.scrape_interval_minutes, start_date=next_run),
            id="indian_market_scraper",
            replace_existing=True,
        )
        _scheduler.start()
        # Still warm market index cache without re-scraping news feeds
        asyncio.create_task(get_market_quotes())
    else:
        _state["next_run_at"] = (now + interval).isoformat()
        _scheduler.add_job(
            run_all_scrapers,
            trigger=IntervalTrigger(minutes=settings.scrape_interval_minutes),
            id="indian_market_scraper",
            replace_existing=True,
        )
        _scheduler.start()
        asyncio.create_task(run_all_scrapers())


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def get_scheduler_state() -> dict[str, Any]:
    return {
        **_state,
        "interval_minutes": settings.scrape_interval_minutes,
    }

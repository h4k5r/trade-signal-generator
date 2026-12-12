import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.db import (
    get_last_scrape_time,
    get_sync_config,
    insert_articles,
    record_scrape_run,
    save_sync_config,
)
from app.scrapers.bse_scraper import fetch_bse_announcements
from app.scrapers.market_data import get_market_quotes
from app.scrapers.rss_scraper import fetch_rss_feeds_by_source

logger = logging.getLogger(__name__)

JOB_ID = "indian_market_scraper"

_scrape_lock = asyncio.Lock()
_scheduler: Optional[AsyncIOScheduler] = None
_state: dict[str, Any] = {
    "last_run_at": None,
    "next_run_at": None,
    "is_running": False,
    "auto_sync_enabled": True,
    "interval_minutes": 20,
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
            if _state["auto_sync_enabled"]:
                _state["next_run_at"] = (
                    now + timedelta(minutes=_state["interval_minutes"])
                ).isoformat()
            else:
                _state["next_run_at"] = None
            return summary
        finally:
            _state["is_running"] = False


def _apply_scheduler_job(start_date: Optional[datetime] = None) -> None:
    if _scheduler is None:
        return
    existing = _scheduler.get_job(JOB_ID)
    if not _state["auto_sync_enabled"]:
        if existing:
            _scheduler.remove_job(JOB_ID)
        _state["next_run_at"] = None
        return

    minutes = _state["interval_minutes"]
    trigger = (
        IntervalTrigger(minutes=minutes, start_date=start_date)
        if start_date
        else IntervalTrigger(minutes=minutes)
    )
    _scheduler.add_job(
        run_all_scrapers,
        trigger=trigger,
        id=JOB_ID,
        replace_existing=True,
    )
    next_dt = start_date or (datetime.now(timezone.utc) + timedelta(minutes=minutes))
    _state["next_run_at"] = next_dt.isoformat()


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return

    cfg = get_sync_config()
    _state["auto_sync_enabled"] = cfg["enabled"]
    _state["interval_minutes"] = cfg["interval_minutes"]

    now = datetime.now(timezone.utc)
    last_db_run = get_last_scrape_time()
    interval = timedelta(minutes=_state["interval_minutes"])
    is_fresh = last_db_run is not None and (now - last_db_run) < interval

    _scheduler = AsyncIOScheduler(timezone=timezone.utc)
    _scheduler.start()

    if not _state["auto_sync_enabled"]:
        if last_db_run is not None:
            _state["last_run_at"] = last_db_run.isoformat()
        _state["next_run_at"] = None
        asyncio.create_task(get_market_quotes())
        return

    if is_fresh and last_db_run is not None:
        next_run = last_db_run + interval
        _state["last_run_at"] = last_db_run.isoformat()
        _apply_scheduler_job(start_date=next_run)
        asyncio.create_task(get_market_quotes())
    else:
        _apply_scheduler_job()
        asyncio.create_task(run_all_scrapers())


def update_auto_sync(enabled: bool, interval_minutes: int) -> dict[str, Any]:
    saved = save_sync_config(enabled, interval_minutes)
    _state["auto_sync_enabled"] = saved["enabled"]
    _state["interval_minutes"] = saved["interval_minutes"]
    _apply_scheduler_job()
    return get_scheduler_state()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def get_scheduler_state() -> dict[str, Any]:
    return dict(_state)

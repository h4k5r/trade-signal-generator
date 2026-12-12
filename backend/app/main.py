import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.db import (
    count_articles,
    get_signals_summary,
    get_source_statuses,
    init_db,
    query_articles,
)
from app.scheduler import (
    get_scheduler_state,
    run_all_scrapers,
    start_scheduler,
    stop_scheduler,
    update_auto_sync,
)
from app.scrapers.market_data import get_market_quotes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="DALAL-TERM API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "scheduler": get_scheduler_state()}


@app.get("/api/news")
async def list_news(
    source: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    impact: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    since: Optional[str] = Query(default=None),
    until: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    offset: int = Query(default=0, ge=0),
):
    items = query_articles(
        source=source,
        category=category,
        sentiment=sentiment,
        impact=impact,
        q=q,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )
    total = count_articles(
        source=source,
        category=category,
        sentiment=sentiment,
        impact=impact,
        q=q,
        since=since,
        until=until,
    )
    return {
        "items": items,
        "count": len(items),
        "total": total,
        "scheduler": get_scheduler_state(),
    }


@app.get("/api/signals/summary")
async def signals_summary():
    return get_signals_summary()


@app.get("/api/sources")
async def list_sources():
    return {
        "sources": get_source_statuses(),
        "scheduler": get_scheduler_state(),
    }


@app.post("/api/scrape/refresh")
async def trigger_refresh(since: Optional[str] = Query(default=None)):
    result = await run_all_scrapers(since=since)
    return {"result": result, "scheduler": get_scheduler_state()}


class SyncConfigPayload(BaseModel):
    enabled: bool = True
    interval_minutes: int = Field(default=20, ge=5, le=1440)


@app.get("/api/scrape/config")
async def get_scrape_config():
    return {"scheduler": get_scheduler_state()}


@app.post("/api/scrape/config")
async def set_scrape_config(payload: SyncConfigPayload):
    state = update_auto_sync(payload.enabled, payload.interval_minutes)
    return {"scheduler": state}


@app.get("/api/market/ticker")
async def market_ticker():
    quotes = await get_market_quotes()
    return {"quotes": quotes}

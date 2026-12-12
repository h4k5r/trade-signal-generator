import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from app.config import settings
from app.scrapers.utils import (
    classify_decision_context,
    classify_sentiment,
    clean_html,
    extract_ticker,
    parse_timestamp_utc,
)

logger = logging.getLogger(__name__)

BSE_WARMUP_URL = "https://www.bseindia.com/corporates/ann.html"
BSE_API_URL = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
BSE_ATTACH_BASE = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/"

BSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.bseindia.com",
    "Referer": "https://www.bseindia.com/",
}


def parse_bse_payload(payload: dict[str, Any], max_items: int = 60) -> list[dict[str, Any]]:
    rows = payload.get("Table") or []
    articles: list[dict[str, Any]] = []
    for row in rows[:max_items]:
        company = clean_html(str(row.get("SLONGNAME") or "")).strip()
        scrip_cd = str(row.get("SCRIP_CD") or "").strip()
        headline = clean_html(str(row.get("NEWSSUB") or row.get("HEADLINE") or "")).strip()
        more = clean_html(str(row.get("MORE") or "")).strip()
        attach_name = str(row.get("ATTACHMENTNAME") or "").strip()
        news_id = str(row.get("NEWSID") or "").strip()

        if not headline:
            continue

        title = f"{company} — {headline}" if company else headline
        attach_url = f"{BSE_ATTACH_BASE}{attach_name}" if attach_name else ""
        url = attach_url or f"https://www.bseindia.com/corporates/ann.html?scrip={scrip_cd}&id={news_id}"
        published_at = parse_timestamp_utc(str(row.get("NEWS_DT") or row.get("DT_TM") or ""))

        summary = more[:1200] if more else headline
        ticker = extract_ticker(title, summary=summary, source="BSE") or scrip_cd
        sentiment = classify_sentiment(title, summary=summary)
        event_type, impact, decision_cue = classify_decision_context(
            title, summary=summary, sentiment=sentiment, source="BSE"
        )

        articles.append(
            {
                "title": title,
                "summary": summary,
                "url": url,
                "attachment_url": attach_url,
                "source": "BSE",
                "category": "FILINGS",
                "ticker": ticker,
                "sentiment": sentiment,
                "event_type": event_type,
                "impact": impact,
                "decision_cue": decision_cue,
                "published_at": published_at,
            }
        )
    return articles


async def fetch_bse_announcements(since_dt: Optional[datetime] = None) -> list[dict[str, Any]]:
    ist = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist)

    if since_dt is not None:
        start_ist = since_dt.astimezone(ist) if since_dt.tzinfo else since_dt.replace(tzinfo=ist)
        days_back = min(max((now_ist.date() - start_ist.date()).days, 1), 14)
    else:
        days_back = 2

    all_items: list[dict[str, Any]] = []
    async with httpx.AsyncClient(
        headers=BSE_HEADERS,
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
    ) as client:
        await client.get(BSE_WARMUP_URL)

        for day_offset in range(0, days_back + 1):
            target_date = (now_ist - timedelta(days=day_offset)).strftime("%Y%m%d")
            params = {
                "pageno": "1",
                "strCat": "-1",
                "strPrevDate": target_date,
                "strScrip": "",
                "strSearch": "P",
                "strToDate": target_date,
                "strType": "C",
                "subcategory": "-1",
            }
            resp = await client.get(BSE_API_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
            items = parse_bse_payload(data, max_items=settings.max_articles_per_feed)
            all_items.extend(items)
            # Default scheduled scrape stops once it has at least one active day
            if since_dt is None and all_items:
                break
    return all_items

import logging
from typing import Any

import feedparser
import httpx

from app.config import RSS_FEEDS, settings
from app.scrapers.utils import (
    classify_decision_context,
    classify_sentiment,
    clean_html,
    extract_ticker,
    parse_timestamp_utc,
)

logger = logging.getLogger(__name__)

RSS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}


def parse_rss_content(
    xml_text: str,
    source: str,
    category: str,
    max_items: int = 60,
) -> list[dict[str, Any]]:
    parsed = feedparser.parse(xml_text)
    articles: list[dict[str, Any]] = []
    for entry in parsed.entries[:max_items]:
        title = clean_html(entry.get("title", ""))
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue

        raw_summary = entry.get("summary") or entry.get("description") or ""
        summary = clean_html(raw_summary)
        published_at = parse_timestamp_utc(
            entry.get("published") or entry.get("updated"),
            entry.get("published_parsed") or entry.get("updated_parsed"),
        )
        ticker = extract_ticker(title, summary=summary, source=source)
        sentiment = classify_sentiment(title, summary=summary)
        event_type, impact, decision_cue = classify_decision_context(
            title, summary=summary, sentiment=sentiment, source=source
        )
        attachment_url = link if (source == "NSE" and link.lower().endswith(".pdf")) else ""

        articles.append(
            {
                "title": title,
                "summary": summary[:1200],
                "url": link,
                "attachment_url": attachment_url,
                "source": source,
                "category": category,
                "ticker": ticker,
                "sentiment": sentiment,
                "event_type": event_type,
                "impact": impact,
                "decision_cue": decision_cue,
                "published_at": published_at,
            }
        )
    return articles


async def fetch_rss_feeds_by_source() -> dict[str, dict[str, Any]]:
    """Fetch all configured RSS feeds grouped by source."""
    results: dict[str, dict[str, Any]] = {}
    async with httpx.AsyncClient(
        headers=RSS_HEADERS,
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
    ) as client:
        for feed in RSS_FEEDS:
            src = feed["source"]
            bucket = results.setdefault(src, {"articles": [], "errors": []})
            try:
                resp = await client.get(feed["url"])
                resp.raise_for_status()
                items = parse_rss_content(
                    resp.text,
                    source=src,
                    category=feed["category"],
                    max_items=settings.max_articles_per_feed,
                )
                bucket["articles"].extend(items)
            except Exception as exc:
                msg = f"{feed['name']}: {exc}"
                logger.warning("RSS scrape failed for %s: %s", feed["url"], exc)
                bucket["errors"].append(msg)
    return results

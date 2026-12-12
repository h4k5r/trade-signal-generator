import logging
import time
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

NSE_INDICES_URL = "https://www.nseindia.com/api/allIndices"
NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}

TARGET_INDICES = [
    ("NIFTY 50", "NIFTY 50"),
    ("NIFTY BANK", "BANKNIFTY"),
    ("INDIA VIX", "INDIA VIX"),
    ("NIFTY IT", "NIFTY IT"),
    ("NIFTY PHARMA", "PHARMA"),
    ("NIFTY AUTO", "AUTO"),
    ("NIFTY FIN SERVICE", "FINNIFTY"),
    ("NIFTY MIDCAP 50", "MIDCAP 50"),
]

_CACHE: dict[str, Any] = {"updated_at": 0.0, "quotes": []}


async def _fetch_nse_indices() -> list[dict[str, Any]]:
    async with httpx.AsyncClient(
        headers=NSE_HEADERS,
        timeout=settings.http_timeout_seconds,
        follow_redirects=True,
    ) as client:
        resp = await client.get(NSE_INDICES_URL)
        resp.raise_for_status()
        rows = resp.json().get("data") or []

    by_name = {str(r.get("index") or "").upper(): r for r in rows}
    quotes: list[dict[str, Any]] = []
    for nse_name, label in TARGET_INDICES:
        row = by_name.get(nse_name)
        if not row:
            continue
        try:
            last_price = float(row.get("last") or 0.0)
            prev_close = float(row.get("previousClose") or last_price)
            pct = float(row.get("percentChange") or 0.0)
            change = round(last_price - prev_close, 2)
            quotes.append(
                {
                    "symbol": nse_name,
                    "label": label,
                    "price": round(last_price, 2),
                    "change": change,
                    "change_pct": round(pct, 2),
                }
            )
        except (TypeError, ValueError):
            continue
    return quotes


async def get_market_quotes(force: bool = False) -> list[dict[str, Any]]:
    ttl = settings.scrape_interval_minutes * 60
    now = time.time()
    if not force and _CACHE["quotes"] and (now - _CACHE["updated_at"] < ttl):
        return _CACHE["quotes"]

    try:
        quotes = await _fetch_nse_indices()
        if quotes:
            _CACHE["quotes"] = quotes
            _CACHE["updated_at"] = now
    except Exception as exc:
        logger.warning("NSE indices fetch failed: %s", exc)
    return _CACHE["quotes"]

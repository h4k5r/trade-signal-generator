import hashlib
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_url_hash(url: str, title: str = "") -> str:
    key = (url or "").strip() or title.strip()
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def init_db(db_path: Optional[str] = None) -> None:
    path = db_path or settings.db_path
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url_hash TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                summary TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL,
                attachment_url TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL,
                category TEXT NOT NULL,
                ticker TEXT NOT NULL DEFAULT '',
                sentiment TEXT NOT NULL DEFAULT 'NEUTRAL',
                event_type TEXT NOT NULL DEFAULT 'MARKET_NEWS',
                impact TEXT NOT NULL DEFAULT 'LOW',
                decision_cue TEXT NOT NULL DEFAULT '',
                published_at TEXT NOT NULL,
                scraped_at TEXT NOT NULL
            );
            """
        )
        cols = {
            r[1] for r in conn.execute("PRAGMA table_info(articles);").fetchall()
        }
        migrations = {
            "sentiment": "ALTER TABLE articles ADD COLUMN sentiment TEXT NOT NULL DEFAULT 'NEUTRAL';",
            "event_type": "ALTER TABLE articles ADD COLUMN event_type TEXT NOT NULL DEFAULT 'MARKET_NEWS';",
            "impact": "ALTER TABLE articles ADD COLUMN impact TEXT NOT NULL DEFAULT 'LOW';",
            "decision_cue": "ALTER TABLE articles ADD COLUMN decision_cue TEXT NOT NULL DEFAULT '';",
        }
        for col, ddl in migrations.items():
            if col not in cols:
                conn.execute(ddl)

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_published_at ON articles(published_at DESC);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_category ON articles(category);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_ticker ON articles(ticker);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_impact ON articles(impact);"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                items_added INTEGER NOT NULL DEFAULT 0,
                error_message TEXT NOT NULL DEFAULT '',
                ran_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_scrape_runs_source_ran ON scrape_runs(source, ran_at DESC);"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        conn.commit()


@contextmanager
def get_conn(db_path: Optional[str] = None):
    path = db_path or settings.db_path
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def insert_articles(articles: list[dict[str, Any]], db_path: Optional[str] = None) -> int:
    if not articles:
        return 0
    now_iso = utc_now_iso()
    added = 0
    with get_conn(db_path) as conn:
        for item in articles:
            url_hash = compute_url_hash(item.get("url", ""), item.get("title", ""))
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO articles (
                    url_hash, title, summary, url, attachment_url,
                    source, category, ticker, sentiment, event_type,
                    impact, decision_cue, published_at, scraped_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    url_hash,
                    item["title"],
                    item.get("summary", ""),
                    item["url"],
                    item.get("attachment_url", ""),
                    item["source"],
                    item["category"],
                    item.get("ticker", ""),
                    item.get("sentiment", "NEUTRAL"),
                    item.get("event_type", "MARKET_NEWS"),
                    item.get("impact", "LOW"),
                    item.get("decision_cue", ""),
                    item["published_at"],
                    now_iso,
                ),
            )
            added += cur.rowcount
        conn.commit()
    return added


def record_scrape_run(
    source: str,
    status: str,
    items_added: int = 0,
    error_message: str = "",
    db_path: Optional[str] = None,
) -> None:
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO scrape_runs (source, status, items_added, error_message, ran_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source, status, items_added, error_message[:500], utc_now_iso()),
        )
        conn.commit()


def get_sync_config(db_path: Optional[str] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT key, value FROM app_config WHERE key IN ('auto_sync_enabled', 'interval_minutes')"
        ).fetchall()
    data = {r["key"]: r["value"] for r in rows}
    enabled = data.get("auto_sync_enabled", "true").lower() == "true"
    try:
        interval = int(data.get("interval_minutes", settings.scrape_interval_minutes))
    except ValueError:
        interval = settings.scrape_interval_minutes
    return {"enabled": enabled, "interval_minutes": max(5, min(interval, 1440))}


def save_sync_config(
    enabled: bool, interval_minutes: int, db_path: Optional[str] = None
) -> dict[str, Any]:
    clamped = max(5, min(int(interval_minutes), 1440))
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_config (key, value) VALUES ('auto_sync_enabled', ?)",
            ("true" if enabled else "false",),
        )
        conn.execute(
            "INSERT OR REPLACE INTO app_config (key, value) VALUES ('interval_minutes', ?)",
            (str(clamped),),
        )
        conn.commit()
    return {"enabled": enabled, "interval_minutes": clamped}


def get_last_scrape_time(db_path: Optional[str] = None) -> Optional[datetime]:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT ran_at FROM scrape_runs WHERE status = 'ok' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not row or not row["ran_at"]:
        return None
    try:
        return datetime.fromisoformat(row["ran_at"])
    except ValueError:
        return None


def _build_where(
    source: Optional[str] = None,
    category: Optional[str] = None,
    sentiment: Optional[str] = None,
    impact: Optional[str] = None,
    q: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if source and source != "ALL":
        sources_list = [s.strip().upper() for s in source.split(",") if s.strip()]
        if len(sources_list) == 1:
            clauses.append("source = ?")
            params.append(sources_list[0])
        elif len(sources_list) > 1:
            placeholders = ",".join("?" for _ in sources_list)
            clauses.append(f"source IN ({placeholders})")
            params.extend(sources_list)
    if category and category != "ALL":
        clauses.append("category = ?")
        params.append(category.upper())
    if sentiment and sentiment != "ALL":
        clauses.append("sentiment = ?")
        params.append(sentiment.upper())
    if impact and impact != "ALL":
        clauses.append("impact = ?")
        params.append(impact.upper())
    if since:
        clauses.append("published_at >= ?")
        params.append(since.strip())
    if until:
        clauses.append("published_at <= ?")
        params.append(until.strip())
    if q:
        like = f"%{q.strip()}%"
        clauses.append("(title LIKE ? OR summary LIKE ? OR ticker LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def query_articles(
    source: Optional[str] = None,
    category: Optional[str] = None,
    sentiment: Optional[str] = None,
    impact: Optional[str] = None,
    q: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db_path: Optional[str] = None,
) -> list[dict[str, Any]]:
    where_sql, params = _build_where(source, category, sentiment, impact, q, since, until)
    sql = f"""
        SELECT id, title, summary, url, attachment_url, source, category,
               ticker, sentiment, event_type, impact, decision_cue,
               published_at, scraped_at
        FROM articles
        {where_sql}
        ORDER BY published_at DESC, id DESC
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])

    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def count_articles(
    source: Optional[str] = None,
    category: Optional[str] = None,
    sentiment: Optional[str] = None,
    impact: Optional[str] = None,
    q: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    db_path: Optional[str] = None,
) -> int:
    where_sql, params = _build_where(source, category, sentiment, impact, q, since, until)
    with get_conn(db_path) as conn:
        row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM articles {where_sql}", params
        ).fetchone()
    return int(row["cnt"]) if row else 0


def get_signals_summary(db_path: Optional[str] = None) -> dict[str, Any]:
    with get_conn(db_path) as conn:
        sent_rows = conn.execute(
            "SELECT sentiment, COUNT(*) AS cnt FROM articles GROUP BY sentiment"
        ).fetchall()
        sent_counts = {"POSITIVE": 0, "NEGATIVE": 0, "NEUTRAL": 0}
        for r in sent_rows:
            if r["sentiment"] in sent_counts:
                sent_counts[r["sentiment"]] = int(r["cnt"])

        high_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM articles WHERE impact = 'HIGH'"
        ).fetchone()
        high_impact = int(high_row["cnt"]) if high_row else 0

        ticker_rows = conn.execute(
            """
            SELECT ticker,
                   COUNT(*) AS total,
                   SUM(CASE WHEN sentiment = 'POSITIVE' THEN 1 ELSE 0 END) AS positive,
                   SUM(CASE WHEN sentiment = 'NEGATIVE' THEN 1 ELSE 0 END) AS negative,
                   SUM(CASE WHEN sentiment = 'NEUTRAL' THEN 1 ELSE 0 END) AS neutral,
                   SUM(CASE WHEN impact = 'HIGH' THEN 1 ELSE 0 END) AS high_impact
            FROM articles
            WHERE ticker != ''
            GROUP BY ticker
            ORDER BY high_impact DESC, total DESC
            LIMIT 12
            """
        ).fetchall()

    top_tickers = [
        {
            "ticker": r["ticker"],
            "total": int(r["total"]),
            "positive": int(r["positive"]),
            "negative": int(r["negative"]),
            "neutral": int(r["neutral"]),
            "high_impact": int(r["high_impact"]),
            "net_score": int(r["positive"]) - int(r["negative"]),
        }
        for r in ticker_rows
    ]

    return {
        "sentiment_counts": {
            **sent_counts,
            "HIGH_IMPACT": high_impact,
            "TOTAL": sum(sent_counts.values()),
        },
        "top_tickers": top_tickers,
    }


def get_source_statuses(db_path: Optional[str] = None) -> list[dict[str, Any]]:
    sources = [
        "NSE",
        "BSE",
        "SEBI",
        "RBI",
        "MONEYCONTROL",
        "ET",
        "LIVEMINT",
        "BIZSTD",
        "CNBCTV18",
        "NDTVPROFIT",
    ]
    with get_conn(db_path) as conn:
        counts = {
            row["source"]: row["cnt"]
            for row in conn.execute(
                "SELECT source, COUNT(*) AS cnt FROM articles GROUP BY source"
            ).fetchall()
        }
        latest_runs: dict[str, dict[str, Any]] = {}
        for src in sources:
            row = conn.execute(
                """
                SELECT status, items_added, error_message, ran_at
                FROM scrape_runs
                WHERE source = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (src,),
            ).fetchone()
            latest_runs[src] = dict(row) if row else {
                "status": "pending",
                "items_added": 0,
                "error_message": "",
                "ran_at": "",
            }

    return [
        {
            "source": src,
            "total_articles": counts.get(src, 0),
            **latest_runs[src],
        }
        for src in sources
    ]

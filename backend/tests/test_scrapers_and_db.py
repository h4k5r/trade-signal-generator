from app.db import (
    count_articles,
    get_signals_summary,
    get_source_statuses,
    get_sync_config,
    init_db,
    insert_articles,
    query_articles,
    record_scrape_run,
    save_sync_config,
)
from app.scrapers.bse_scraper import parse_bse_payload
from app.scrapers.rss_scraper import parse_rss_content
from app.scrapers.utils import classify_decision_context, classify_sentiment, extract_ticker


SAMPLE_NSE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>NSE Corporate Announcements</title>
    <item>
      <title>RELIANCE - Outcome of Board Meeting</title>
      <link>https://nsearchives.nseindia.com/corporate/RELIANCE_123.pdf</link>
      <description><![CDATA[<p>Board approved Q3 financial results.</p>]]></description>
      <pubDate>Fri, 12 Dec 2026 09:30:00 +0530</pubDate>
    </item>
  </channel>
</rss>
"""

SAMPLE_BSE_PAYLOAD = {
    "Table": [
        {
            "SLONGNAME": "Tata Consultancy Services Ltd",
            "SCRIP_CD": "532540",
            "NEWSSUB": "Intimation of Earnings Call",
            "MORE": "Earnings call scheduled for 17:00 IST.",
            "ATTACHMENTNAME": "tcs_earnings.pdf",
            "NEWSID": "998877",
            "NEWS_DT": "2026-12-12T04:15:00.000",
        }
    ]
}


def test_parse_rss_nse_extracts_ticker_and_pdf():
    items = parse_rss_content(SAMPLE_NSE_RSS, source="NSE", category="FILINGS")
    assert len(items) == 1
    item = items[0]
    assert item["ticker"] == "RELIANCE"
    assert item["attachment_url"].endswith(".pdf")
    assert item["summary"] == "Board approved Q3 financial results."
    assert item["source"] == "NSE"


def test_parse_bse_payload_normalizes_fields():
    items = parse_bse_payload(SAMPLE_BSE_PAYLOAD)
    assert len(items) == 1
    item = items[0]
    assert item["source"] == "BSE"
    assert item["ticker"] == "TCS"
    assert "Tata Consultancy Services Ltd" in item["title"]
    assert item["attachment_url"].endswith("tcs_earnings.pdf")


def test_db_deduplication_and_filtering(tmp_path):
    db_file = str(tmp_path / "test_terminal.db")
    init_db(db_file)

    nse_items = parse_rss_content(SAMPLE_NSE_RSS, source="NSE", category="FILINGS")
    bse_items = parse_bse_payload(SAMPLE_BSE_PAYLOAD)

    assert insert_articles(nse_items + bse_items, db_path=db_file) == 2
    # Duplicate insert should be ignored
    assert insert_articles(nse_items, db_path=db_file) == 0

    all_rows = query_articles(db_path=db_file)
    assert len(all_rows) == 2

    nse_only = query_articles(source="NSE", db_path=db_file)
    assert len(nse_only) == 1
    assert nse_only[0]["ticker"] == "RELIANCE"

    multi_src = query_articles(source="NSE,BSE", db_path=db_file)
    assert len(multi_src) == 2

    since_filtered = query_articles(since="2026-12-12T04:10:00+00:00", db_path=db_file)
    assert len(since_filtered) == 1
    assert since_filtered[0]["source"] == "BSE"

    search_tcs = query_articles(q="Earnings", db_path=db_file)
    assert len(search_tcs) == 1
    assert search_tcs[0]["source"] == "BSE"

    record_scrape_run("NSE", "ok", items_added=1, db_path=db_file)
    statuses = {s["source"]: s for s in get_source_statuses(db_path=db_file)}
    assert statuses["NSE"]["status"] == "ok"
    assert statuses["NSE"]["total_articles"] == 1


def test_sentiment_and_symbol_extraction():
    assert classify_sentiment("Reliance Industries surges 5% on record profit") == "POSITIVE"
    assert classify_sentiment("PI Industries shares crash 15% to 52-week low") == "NEGATIVE"
    assert classify_sentiment("Board meeting scheduled for Friday") == "NEUTRAL"

    assert extract_ticker("Tata Consultancy Services wins deal") == "TCS"
    assert extract_ticker("PI Industries shares crash 15%") == "PIIND"

    ev_type, impact, cue = classify_decision_context(
        "PI Industries shares crash 15% as BofA downgrades stock",
        sentiment="NEGATIVE",
        source="MONEYCONTROL",
    )
    assert ev_type == "RATING_CALL"
    assert impact == "HIGH"
    assert "Bearish / Risk Flag" in cue


def test_signals_summary_and_count(tmp_path):
    db_file = str(tmp_path / "test_signals.db")
    init_db(db_file)
    nse_items = parse_rss_content(SAMPLE_NSE_RSS, source="NSE", category="FILINGS")
    bse_items = parse_bse_payload(SAMPLE_BSE_PAYLOAD)
    insert_articles(nse_items + bse_items, db_path=db_file)

    assert count_articles(db_path=db_file) == 2
    summary = get_signals_summary(db_path=db_file)
    assert summary["sentiment_counts"]["TOTAL"] == 2
    assert len(summary["top_tickers"]) == 2

    cfg = get_sync_config(db_path=db_file)
    assert cfg["enabled"] is True
    assert cfg["interval_minutes"] == 20
    updated = save_sync_config(False, 10, db_path=db_file)
    assert updated == {"enabled": False, "interval_minutes": 10}
    assert get_sync_config(db_path=db_file) == {"enabled": False, "interval_minutes": 10}

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    scrape_interval_minutes: int = 20
    db_path: str = "/data/terminal.db"
    http_timeout_seconds: float = 15.0
    max_articles_per_feed: int = 60

    model_config = {"env_prefix": "", "case_sensitive": False}


settings = Settings()

RSS_FEEDS = [
    {
        "source": "NSE",
        "category": "FILINGS",
        "name": "NSE Corporate Announcements",
        "url": "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
    },
    {
        "source": "NSE",
        "category": "CORP_ACTION",
        "name": "NSE Corporate Actions",
        "url": "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml",
    },
    {
        "source": "NSE",
        "category": "CORP_ACTION",
        "name": "NSE Board Meetings",
        "url": "https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml",
    },
    {
        "source": "MONEYCONTROL",
        "category": "MARKETS",
        "name": "Moneycontrol Markets",
        "url": "https://news.google.com/rss/search?q=site:moneycontrol.com/news/business/markets+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    },
    {
        "source": "MONEYCONTROL",
        "category": "MARKETS",
        "name": "Moneycontrol Stocks",
        "url": "https://news.google.com/rss/search?q=site:moneycontrol.com/news/business/stocks+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    },
    {
        "source": "ET",
        "category": "MARKETS",
        "name": "Economic Times Markets",
        "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977085680.cms",
    },
    {
        "source": "LIVEMINT",
        "category": "MARKETS",
        "name": "LiveMint Markets",
        "url": "https://www.livemint.com/rss/markets",
    },
    {
        "source": "SEBI",
        "category": "REGULATORY",
        "name": "SEBI Circulars & Orders",
        "url": "https://www.sebi.gov.in/sebirss.xml",
    },
    {
        "source": "RBI",
        "category": "REGULATORY",
        "name": "RBI Press Releases",
        "url": "https://www.rbi.org.in/pressreleases_rss.xml",
    },
    {
        "source": "BIZSTD",
        "category": "MARKETS",
        "name": "Business Standard Markets",
        "url": "https://www.business-standard.com/rss/markets-106.rss",
    },
    {
        "source": "CNBCTV18",
        "category": "MARKETS",
        "name": "CNBC-TV18 Markets",
        "url": "https://news.google.com/rss/search?q=site:cnbctv18.com/market+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    },
    {
        "source": "NDTVPROFIT",
        "category": "MARKETS",
        "name": "NDTV Profit Markets",
        "url": "https://news.google.com/rss/search?q=site:ndtvprofit.com/markets+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    },
]

MARKET_TICKERS = [
    {"symbol": "^NSEI", "label": "NIFTY 50"},
    {"symbol": "^BSESN", "label": "SENSEX"},
    {"symbol": "^NSEBANK", "label": "BANKNIFTY"},
    {"symbol": "RELIANCE.NS", "label": "RELIANCE"},
    {"symbol": "TCS.NS", "label": "TCS"},
    {"symbol": "HDFCBANK.NS", "label": "HDFCBANK"},
    {"symbol": "INFY.NS", "label": "INFY"},
    {"symbol": "ICICIBANK.NS", "label": "ICICIBANK"},
]

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Optional

from bs4 import BeautifulSoup

COMMON_TICKERS = {
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "BHARTIARTL",
    "ITC", "KOTAKBANK", "LT", "AXISBANK", "WIPRO", "HINDUNILVR", "BAJFINANCE",
    "MARUTI", "SUNPHARMA", "TITAN", "ADANIENT", "ADANIPORTS", "TATAMOTORS",
    "TATASTEEL", "JSWSTEEL", "NTPC", "POWERGRID", "ONGC", "COALINDIA",
    "HCLTECH", "TECHM", "ULTRACEMCO", "ASIANPAINT", "ZOMATO", "PAYTM", "NYKAA",
    "INDIGO", "HAL", "BEL", "BHEL", "IRCTC", "LICI", "JIOFIN", "TRENT",
    "IGL", "MAHABANK", "PIIND", "JSWENERGY", "NAZARA", "APOLLO", "CIPLA",
    "DRREDDY", "NIFTY", "SENSEX", "BANKNIFTY", "SWIGGY", "DMART", "VEDL",
}

COMPANY_TO_SYMBOL: list[tuple[str, str]] = [
    ("reliance industries", "RELIANCE"),
    ("reliance", "RELIANCE"),
    ("tata consultancy", "TCS"),
    ("hdfc bank", "HDFCBANK"),
    ("icici bank", "ICICIBANK"),
    ("state bank of india", "SBIN"),
    ("infosys", "INFY"),
    ("bharti airtel", "BHARTIARTL"),
    ("larsen & toubro", "LT"),
    ("bajaj finance", "BAJFINANCE"),
    ("tata motors", "TATAMOTORS"),
    ("tata steel", "TATASTEEL"),
    ("jsw energy", "JSWENERGY"),
    ("jsw steel", "JSWSTEEL"),
    ("adani enterprises", "ADANIENT"),
    ("adani ports", "ADANIPORTS"),
    ("adani green", "ADANIGREEN"),
    ("adani power", "ADANIPOWER"),
    ("pi industries", "PIIND"),
    ("apollo micro", "APOLLO"),
    ("nazara technologies", "NAZARA"),
    ("indraprastha gas", "IGL"),
    ("bank of maharashtra", "MAHABANK"),
    ("hindustan unilever", "HINDUNILVR"),
    ("hindustan aeronautics", "HAL"),
    ("bharat electronics", "BEL"),
    ("coal india", "COALINDIA"),
    ("axis bank", "AXISBANK"),
    ("kotak mahindra", "KOTAKBANK"),
    ("indusind bank", "INDUSINDBK"),
    ("maruti suzuki", "MARUTI"),
    ("mahindra & mahindra", "M&M"),
    ("sun pharma", "SUNPHARMA"),
    ("dr reddy", "DRREDDY"),
    ("asian paints", "ASIANPAINT"),
    ("ultratech cement", "ULTRACEMCO"),
    ("tech mahindra", "TECHM"),
    ("hcl tech", "HCLTECH"),
    ("interglobe aviation", "INDIGO"),
    ("indigo", "INDIGO"),
    ("zomato", "ETERNAL"),
    ("swiggy", "SWIGGY"),
    ("paytm", "PAYTM"),
    ("titan", "TITAN"),
    ("wipro", "WIPRO"),
    ("trent", "TRENT"),
    ("vedanta", "VEDL"),
    ("avenue supermarts", "DMART"),
    ("nifty 50", "NIFTY"),
    ("nifty", "NIFTY"),
    ("sensex", "SENSEX"),
    ("bank nifty", "BANKNIFTY"),
    ("banknifty", "BANKNIFTY"),
]

POSITIVE_TERMS = (
    "surge", "surges", "surged", "rally", "rallies", "rallied", "gain", "gains",
    "jump", "jumps", "jumped", "soar", "soars", "soared", "rise", "rises", "rose",
    "record high", "all-time high", "52-week high", "profit", "profits", "beat",
    "beats", "upgrade", "upgrades", "upgraded", "outperform", "bullish", "buy call",
    "approved", "approval", "allotment", "dividend", "bonus", "order win", "bagged",
    "awarded", "expansion", "growth", "strong", "rebound", "recovery", "boost",
    "positive", "upside", "recommends", "buy",
)

NEGATIVE_TERMS = (
    "crash", "crashes", "crashed", "plunge", "plunges", "plunged", "slump", "slumps",
    "fall", "falls", "fell", "drop", "drops", "dropped", "decline", "declines",
    "tumble", "tumbles", "tumbled", "loss", "losses", "miss", "misses", "missed",
    "downgrade", "downgrades", "downgraded", "underperform", "bearish", "sell call",
    "penalty", "fine", "fined", "fraud", "default", "defaulter", "resign", "resignation",
    "probe", "investigation", "banned", "suspend", "suspended", "warning", "weak",
    "cut", "cuts", "52-week low", "selloff", "sell-off", "slips", "sinks", "negative",
    "downside", "recovery certificate",
)

EVENT_RULES: list[tuple[str, str, tuple[str, ...]]] = [
    ("EARNINGS", "HIGH", ("q1", "q2", "q3", "q4", "quarterly results", "financial results", "ebitda", "pat", "revenue", "earnings")),
    ("ORDER_WIN", "HIGH", ("order win", "bagged", "awarded", "contract", "loan agreements", "agreement")),
    ("REGULATORY", "HIGH", ("sebi", "rbi", "recovery certificate", "penalty", "fine", "enforcement", "circular", "repo rate", "monetary policy")),
    ("BLOCK_DEAL", "HIGH", ("stake", "bulk deal", "block deal", "fii", "dii", "gqg", "sells", "buys", "allotment", "preferential", "warrants")),
    ("RATING_CALL", "HIGH", ("downgrade", "upgrade", "target price", "bofa", "jefferies", "morgan stanley", "goldman", "recommends", "brokerage")),
    ("DIVIDEND_CORP", "MEDIUM", ("dividend", "bonus", "split", "buyback", "board meeting", "agm", "egm")),
    ("M_AND_A", "HIGH", ("acquisition", "acquire", "merger", "demerger", "joint venture", "restructuring")),
]


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def parse_timestamp_utc(raw_date: Optional[str], struct_time_val: Any = None) -> str:
    if struct_time_val:
        try:
            dt = datetime(*struct_time_val[:6], tzinfo=timezone.utc)
            return dt.isoformat()
        except Exception:
            pass

    if raw_date:
        s = raw_date.strip()
        try:
            dt = parsedate_to_datetime(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except Exception:
            pass
        for fmt in (
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%d-%b-%Y %H:%M:%S",
            "%d-%m-%Y %H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
        ):
            try:
                dt = datetime.strptime(s[:26], fmt)
                return dt.replace(tzinfo=timezone.utc).isoformat()
            except ValueError:
                continue

    return datetime.now(timezone.utc).isoformat()


def extract_ticker(title: str, summary: str = "", source: str = "") -> str:
    if not title:
        return ""
    if source == "NSE":
        m = re.match(r"^([A-Z0-9&]{2,15})\s*[-:|]", title.strip())
        if m:
            return m.group(1)

    combined = f"{title} {summary}".lower()
    for name, sym in COMPANY_TO_SYMBOL:
        if name in combined:
            return sym

    upper_tokens = re.findall(r"\b[A-Z]{2,12}\b", title)
    for tok in upper_tokens:
        if tok in COMMON_TICKERS:
            return tok
    return ""


def classify_sentiment(title: str, summary: str = "") -> str:
    text = f"{title} {summary}".lower()
    pos_score = sum(1 for term in POSITIVE_TERMS if re.search(rf"\b{re.escape(term)}\b", text))
    neg_score = sum(1 for term in NEGATIVE_TERMS if re.search(rf"\b{re.escape(term)}\b", text))
    if pos_score > neg_score:
        return "POSITIVE"
    if neg_score > pos_score:
        return "NEGATIVE"
    return "NEUTRAL"


def classify_decision_context(
    title: str,
    summary: str = "",
    sentiment: str = "NEUTRAL",
    source: str = "",
) -> tuple[str, str, str]:
    """Return (event_type, impact, decision_cue) for actionable reader triage."""
    text = f"{title} {summary}".lower()
    event_type = "MARKET_NEWS"
    impact = "LOW"

    for ev_type, ev_impact, keywords in EVENT_RULES:
        if any(kw in text for kw in keywords):
            event_type = ev_type
            impact = ev_impact
            break

    if source in ("NSE", "BSE") and impact == "LOW":
        impact = "MEDIUM"
    if source in ("SEBI", "RBI") and event_type == "MARKET_NEWS":
        event_type = "REGULATORY"
        impact = "HIGH"

    cue_map = {
        "EARNINGS": "Earnings / Financial Results — Check margin, YoY growth, and guidance.",
        "ORDER_WIN": "Contract / Agreement Catalyst — Verify deal size vs. annual revenue.",
        "REGULATORY": "SEBI / RBI Regulatory Action — Assess compliance or sector-wide impact.",
        "BLOCK_DEAL": "Institutional / Equity Flow — Track dilution, promoter or FII/DII conviction.",
        "RATING_CALL": "Brokerage / Price Action — Watch opening gap and volume follow-through.",
        "DIVIDEND_CORP": "Corporate Action — Note record date / ex-date and capital return yield.",
        "M_AND_A": "M&A / Restructuring — Evaluate valuation multiple and balance-sheet impact.",
    }
    base_cue = cue_map.get(event_type, "Market Commentary — Cross-check with NIFTY/sector trend.")
    if sentiment == "POSITIVE":
        cue = f"Bullish Bias: {base_cue}"
    elif sentiment == "NEGATIVE":
        cue = f"Bearish / Risk Flag: {base_cue}"
    else:
        cue = base_cue

    return event_type, impact, cue

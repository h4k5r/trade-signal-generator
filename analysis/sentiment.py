"""
Sentiment analysis module using VADER on yfinance news items.

Mirrors the structure of fundamental.py and technical.py:
  - get_sentiment_data()         → (df_values, df_grades, df_signal)
  - calculate_sentiment_signal() → weighted score + pipeline status
  - SENTIMENT_WEIGHTS            → per-metric weight dict (documented)
"""
import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from clients.yfinance_client import get_ticker

# ---------------------------------------------------------------------------
# VADER analyser (shared instance — thread-safe for reads)
# ---------------------------------------------------------------------------
_ANALYSER = SentimentIntensityAnalyzer()

# ---------------------------------------------------------------------------
# Weights for each sentiment metric used in calculate_sentiment_signal.
# Higher weight = more influence on the final sentiment_score.
# ---------------------------------------------------------------------------
SENTIMENT_WEIGHTS: dict[str, float] = {
    # Compound score is the single best overall VADER measure (-1 to +1
    # normalised).  It gets the highest weight because it captures the net
    # sentiment of the entire article title.
    'avg_compound':       10.0,   # Highest weight: best single-number summary of overall sentiment.

    # Positive / negative ratios tell us the *balance* of sentiment, not just
    # the average: a stock with 80 % positive articles is more convincing than
    # one with 50 % positive and 50 % negative.
    'pct_positive':        6.0,   # High weight: breadth of positive coverage signals broad optimism.
    'pct_negative':        6.0,   # High weight: breadth of negative coverage is an important risk flag.

    # Recency matters — a spike in negativity in the latest articles is more
    # actionable than a negative article from three months ago.
    'recent_compound':     8.0,   # High weight: most recent 5 headlines carry more timely signal.

    # Volume of news can itself be informative (good or bad coverage).
    # But it is noisier, so it receives a moderate weight.
    'news_volume':         3.0,   # Low weight: absolute count is a weak standalone signal.

    # Neutral-heavy coverage could mean the story is factual / benign, or that
    # meaningful signal is sparse.  It acts as a softening factor.
    'pct_neutral':         2.0,   # Lowest weight: high neutrality means little useful information.
}

# Compound score thresholds (VADER convention)
POSITIVE_THRESHOLD =  0.05   # compound >= +0.05 → positive article
NEGATIVE_THRESHOLD = -0.05   # compound <= -0.05 → negative article

# News volume that counts as "enough data" for grading
MIN_NEWS_COUNT = 5


# ---------------------------------------------------------------------------
# Primary entry-point
# ---------------------------------------------------------------------------

def get_sentiment_data(
    symbol: str,
    max_articles: int = 50,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Fetch yfinance news for *symbol*, score each headline / title with VADER,
    and return three DataFrames.

    Args:
        symbol:       Ticker symbol (e.g. 'AAPL', 'RELIANCE.NS').
        max_articles: Maximum number of news items to analyse (default 50).

    Returns:
        df_values  – symbol + raw sentiment metrics.
        df_grades  – symbol + 'Pass' / 'Fail' / 'N/A' per metric.
        df_signal  – symbol + sentiment_score (%) + pipeline_status.
    """
    ticker = get_ticker(symbol)
    news   = ticker.get_news(count=max_articles)

    if not news:
        raise ValueError(f"No news returned for '{symbol}'.")

    # Score each article
    scored = _score_articles(news)

    # Aggregate metrics
    n = len(scored)
    compounds   = [s["compound"] for s in scored]
    avg_compound  = sum(compounds) / n
    pct_positive  = sum(1 for c in compounds if c >= POSITIVE_THRESHOLD) / n * 100
    pct_negative  = sum(1 for c in compounds if c <= NEGATIVE_THRESHOLD) / n * 100
    pct_neutral   = 100 - pct_positive - pct_negative

    # Recency: average compound of the most-recent 5 articles
    recent_n        = min(5, n)
    recent_compound = sum(compounds[:recent_n]) / recent_n

    values: dict = {
        "symbol":          symbol,
        "news_count":      n,
        "avg_compound":    round(avg_compound,   4),
        "recent_compound": round(recent_compound, 4),
        "pct_positive":    round(pct_positive,   2),
        "pct_negative":    round(pct_negative,   2),
        "pct_neutral":     round(pct_neutral,    2),
    }

    # Grade
    grades = _grade_sentiment(values)

    # Replace None with 'N/A' for values DataFrame
    final_values = {k: ("N/A" if v is None else v) for k, v in values.items()}

    df_values = pd.DataFrame([final_values])
    df_grades = pd.DataFrame([grades])
    df_signal = calculate_sentiment_signal(df_grades)

    return df_values, df_grades, df_signal


def get_scored_articles(
    symbol: str,
    max_articles: int = 50,
) -> pd.DataFrame:
    """
    Return a DataFrame of raw scored articles — useful for inspecting
    individual headlines and their VADER scores.

    Columns: title, compound, positive, negative, neutral
    """
    ticker  = get_ticker(symbol)
    news    = ticker.get_news(count=max_articles)

    if not news:
        return pd.DataFrame()

    rows = []
    for article, scores in zip(news, _score_articles(news)):
        title = _extract_title(article)
        rows.append({
            "title":    title,
            "compound": scores["compound"],
            "positive": scores["pos"],
            "negative": scores["neg"],
            "neutral":  scores["neu"],
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Grading helper
# ---------------------------------------------------------------------------

def _grade_sentiment(values: dict) -> dict:
    """Evaluate sentiment metrics and return a grades dict."""
    n             = values.get("news_count", 0)
    avg_compound  = values.get("avg_compound")
    recent_cmp    = values.get("recent_compound")
    pct_positive  = values.get("pct_positive")
    pct_negative  = values.get("pct_negative")
    pct_neutral   = values.get("pct_neutral")

    grades: dict = {"symbol": values["symbol"]}

    # avg_compound: >= +0.05 → broadly positive coverage
    grades["avg_compound"]   = (
        "N/A" if avg_compound is None
        else "Pass" if avg_compound >= POSITIVE_THRESHOLD
        else "Fail"
    )

    # recent_compound: are the *latest* stories positive?
    grades["recent_compound"] = (
        "N/A" if recent_cmp is None
        else "Pass" if recent_cmp >= POSITIVE_THRESHOLD
        else "Fail"
    )

    # pct_positive: >= 50 % of articles are positively toned
    grades["pct_positive"] = (
        "N/A" if pct_positive is None
        else "Pass" if pct_positive >= 50.0
        else "Fail"
    )

    # pct_negative: < 30 % of articles are negatively toned
    grades["pct_negative"] = (
        "N/A" if pct_negative is None
        else "Pass" if pct_negative < 30.0
        else "Fail"
    )

    # pct_neutral: neutral articles are benign; always pass (low weight anyway)
    grades["pct_neutral"] = "Pass" if pct_neutral is not None else "N/A"

    # news_volume: enough articles to be statistically meaningful
    grades["news_volume"] = "Pass" if n >= MIN_NEWS_COUNT else "Fail"

    return grades


# ---------------------------------------------------------------------------
# Signal / scoring
# ---------------------------------------------------------------------------

def calculate_sentiment_signal(
    df_pass_fail: pd.DataFrame,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """
    Calculate a weighted aggregate sentiment score and pipeline status.

    Args:
        df_pass_fail: DataFrame from get_sentiment_data with Pass/Fail/N/A grades.
        weights:      Optional custom weights.  Defaults to SENTIMENT_WEIGHTS.

    Returns:
        DataFrame with: symbol, sentiment_score (0–100 %), pipeline_status.

    Status thresholds:
        >= 75  →  POSITIVE   (broadly bullish news environment)
        >= 50  →  NEUTRAL    (mixed / insufficient signal)
        < 50   →  NEGATIVE   (bearish news environment — caution)
    """
    if weights is None:
        weights = SENTIMENT_WEIGHTS

    def _row_score(row: pd.Series) -> float:
        earned = 0.0
        total  = 0.0
        for metric, w in weights.items():
            if metric not in row.index:
                continue
            grade = row[metric]
            if grade == "N/A":
                continue
            total += w
            if grade == "Pass":
                earned += w
        return (earned / total * 100) if total > 0 else 0.0

    sentiment_score = df_pass_fail.apply(_row_score, axis=1)

    def determine_status(score: float) -> str:
        if score >= 75: return "POSITIVE"    # Bullish news environment
        if score >= 50: return "NEUTRAL"     # Mixed signal
        return "NEGATIVE"                    # Bearish news — caution

    return pd.DataFrame({
        "symbol":          df_pass_fail["symbol"],
        "sentiment_score": sentiment_score,
        "pipeline_status": sentiment_score.apply(determine_status),
    })


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _extract_title(article: dict) -> str:
    """
    Safely extract the title / headline from a yfinance news item.
    yfinance returns nested dicts; the text is buried in different keys
    depending on the API version.
    """
    # yfinance ≥ 0.2.x nests results under 'content'
    content = article.get("content", {})
    if content:
        return (
            content.get("title")
            or content.get("summary")
            or ""
        )
    # Older / flat format
    return (
        article.get("title")
        or article.get("headline")
        or article.get("summary")
        or ""
    )


def _score_articles(news: list[dict]) -> list[dict]:
    """
    Score a list of yfinance news items with VADER.
    Returns a list of score dicts in the same order as *news*.
    Each dict has keys: compound, pos, neg, neu.
    """
    scores = []
    for article in news:
        title = _extract_title(article)
        if not title:
            scores.append({"compound": 0.0, "pos": 0.0, "neg": 0.0, "neu": 1.0})
        else:
            scores.append(_ANALYSER.polarity_scores(title))
    return scores

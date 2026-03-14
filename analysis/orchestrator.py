"""
Orchestrator module — combines fundamental, technical, and sentiment analysis
into a single composite score and final investment signal.

Architecture
------------
Each sub-module independently returns scores scaled 0–100.
The orchestrator applies configurable weights to these three scores,
computes a weighted average, and maps the result to a human-readable signal.

    fundamental_score  ×  WEIGHT_FUNDAMENTAL
    technical_score    ×  WEIGHT_TECHNICAL
    sentiment_score    ×  WEIGHT_SENTIMENT
    ──────────────────────────────────────────
    overall_score  =  weighted average (0–100)

Final Signal thresholds (default):
    >= 70  →  STRONG BUY    (all or most signals aligned bullishly)
    >= 55  →  BUY           (majority of signals positive)
    >= 45  →  HOLD          (mixed / ambiguous signals)
    >= 30  →  AVOID         (majority of signals weak or negative)
    <  30  →  REJECT        (fundamentals or technicals are poor)
"""
from __future__ import annotations

import pandas as pd

from analysis.fundamental import get_fundamental_data
from analysis.technical   import get_technical_data
from analysis.sentiment   import get_sentiment_data

# ---------------------------------------------------------------------------
# Default pipeline weights
# ---------------------------------------------------------------------------
# Fundamentals dominate because they capture long-term intrinsic value.
# Technical analysis is the second most important filter — it confirms
# whether the market agrees with the fundamental thesis right now.
# Sentiment is a supporting signal; it is noisier and can be transient.
WEIGHT_FUNDAMENTAL: float = 0.50   # 50 % — primary screen, drives long-term quality
WEIGHT_TECHNICAL:   float = 0.30   # 30 % — timing & trend confirmation
WEIGHT_SENTIMENT:   float = 0.20   # 20 % — news mood, most transient signal

# Final signal thresholds
SIGNAL_THRESHOLDS: dict[str, float] = {
    "STRONG BUY": 70.0,
    "BUY":        55.0,
    "HOLD":       45.0,
    "AVOID":      30.0,
    # < 30 → REJECT
}

# ---------------------------------------------------------------------------
# Price target configuration
# ---------------------------------------------------------------------------
# Conservative scenario: apply a discount to sector-agnostic median multiples
# Base scenario:        use yfinance analyst target when available, else blend
# Optimistic scenario:  apply a premium to reflect bull-case growth assumptions
#
# Multiple benchmarks used (only those with valid data will contribute):
#   PE_TARGET_MULTIPLE  – target P/E for the stock in a fair-value scenario
#   PB_TARGET_MULTIPLE  – target P/B
#   PS_TARGET_MULTIPLE  – target P/S
PE_TARGET_MULTIPLE_CONSERVATIVE = 15.0
PE_TARGET_MULTIPLE_BASE         = 20.0
PE_TARGET_MULTIPLE_OPTIMISTIC   = 28.0

PB_TARGET_MULTIPLE_CONSERVATIVE = 2.0
PB_TARGET_MULTIPLE_BASE         = 3.0
PB_TARGET_MULTIPLE_OPTIMISTIC   = 5.0

PS_TARGET_MULTIPLE_CONSERVATIVE = 2.0
PS_TARGET_MULTIPLE_BASE         = 4.0
PS_TARGET_MULTIPLE_OPTIMISTIC   = 7.0


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyse(
    symbol: str,
    weight_fundamental: float = WEIGHT_FUNDAMENTAL,
    weight_technical:   float = WEIGHT_TECHNICAL,
    weight_sentiment:   float = WEIGHT_SENTIMENT,
    fundamental_period: str  = "1y",
    technical_period:   str  = "1y",
    max_news_articles:  int  = 50,
) -> dict:
    """
    Run all three analysis pipelines for *symbol* and return a rich results dict.

    Args:
        symbol:             Ticker symbol (e.g. 'AAPL', 'RELIANCE.NS').
        weight_fundamental: Weight for fundamental score (default 0.50).
        weight_technical:   Weight for technical score   (default 0.30).
        weight_sentiment:   Weight for sentiment score   (default 0.20).
        fundamental_period: yfinance history period for fundamental (default '1y').
        technical_period:   yfinance history period for technical   (default '1y').
        max_news_articles:  Max articles to score for sentiment     (default 50).

    Returns:
        A dict with keys:
          - summary       → single-row DataFrame with all scores + final signal
          - fundamental   → {'values', 'grades', 'signal'} DataFrames
          - technical     → {'values', 'grades', 'signal'} DataFrames
          - sentiment     → {'values', 'grades', 'signal'} DataFrames
    """
    # Normalise weights so they always sum to 1.0
    total_w = weight_fundamental + weight_technical + weight_sentiment
    wf = weight_fundamental / total_w
    wt = weight_technical   / total_w
    ws = weight_sentiment   / total_w

    errors: dict[str, str] = {}

    # ---- Fundamental ----
    fund_values = fund_grades = fund_signal = None
    fund_score  = 0.0
    try:
        fund_values, fund_grades, fund_signal = get_fundamental_data(symbol)
        fund_score = float(fund_signal["fundamental_score"].iloc[0])
    except Exception as exc:
        errors["fundamental"] = str(exc)

    # ---- Technical ----
    tech_values = tech_grades = tech_signal = None
    tech_score  = 0.0
    try:
        tech_values, tech_grades, tech_signal = get_technical_data(
            symbol, period=technical_period
        )
        tech_score = float(tech_signal["technical_score"].iloc[0])
    except Exception as exc:
        errors["technical"] = str(exc)

    # ---- Sentiment ----
    sent_values = sent_grades = sent_signal = None
    sent_score  = 0.0
    try:
        sent_values, sent_grades, sent_signal = get_sentiment_data(
            symbol, max_articles=max_news_articles
        )
        sent_score = float(sent_signal["sentiment_score"].iloc[0])
    except Exception as exc:
        errors["sentiment"] = str(exc)

    # ---- Composite score ----
    # If a module errored we redistribute its weight proportionally so that the
    # score is still 0–100 and doesn't unfairly penalise the stock.
    active_weight = (
        (wf if fund_signal is not None else 0.0)
        + (wt if tech_signal is not None else 0.0)
        + (ws if sent_signal is not None else 0.0)
    )
    if active_weight > 0:
        overall_score = (
            (fund_score * (wf if fund_signal is not None else 0.0))
            + (tech_score * (wt if tech_signal is not None else 0.0))
            + (sent_score * (ws if sent_signal is not None else 0.0))
        ) / active_weight
    else:
        overall_score = 0.0

    final_signal = _determine_final_signal(overall_score)

    # ---- Price targets --------------------------------------------------
    price_targets = None
    try:
        price_targets = calculate_price_targets(symbol)
    except Exception as exc:
        errors["price_targets"] = str(exc)

    # Extract blended row for summary
    blended_row = (
        price_targets[price_targets["method"] == "BLENDED (avg)"].iloc[0]
        if price_targets is not None and not price_targets.empty
        else None
    )

    # ---- Summary DataFrame ----
    summary_data: dict = {
        "symbol":             symbol,
        "current_price":      blended_row["current_price"] if blended_row is not None else None,
        "fundamental_score":  round(fund_score,    2),
        "technical_score":    round(tech_score,    2),
        "sentiment_score":    round(sent_score,    2),
        "overall_score":      round(overall_score, 2),
        "final_signal":       final_signal,
        # Blended price targets
        "conservative_target":  blended_row["conservative_target"]  if blended_row is not None else None,
        "base_target":          blended_row["base_target"]           if blended_row is not None else None,
        "optimistic_target":    blended_row["optimistic_target"]     if blended_row is not None else None,
        "conservative_upside%": blended_row.get("conservative_upside_%") if blended_row is not None else None,
        "base_upside%":         blended_row.get("base_upside_%")         if blended_row is not None else None,
        "optimistic_upside%":   blended_row.get("optimistic_upside_%")   if blended_row is not None else None,
        "weights_used":       f"F={wf:.0%} / T={wt:.0%} / S={ws:.0%}",
        "errors":             ", ".join(f"{k}: {v}" for k, v in errors.items()) or None,
    }

    summary = pd.DataFrame([summary_data])

    return {
        "summary":       summary,
        "price_targets": price_targets,
        "fundamental":   {"values": fund_values, "grades": fund_grades, "signal": fund_signal},
        "technical":     {"values": tech_values, "grades": tech_grades, "signal": tech_signal},
        "sentiment":     {"values": sent_values, "grades": sent_grades, "signal": sent_signal},
    }


def analyse_many(
    symbols: list[str],
    weight_fundamental: float = WEIGHT_FUNDAMENTAL,
    weight_technical:   float = WEIGHT_TECHNICAL,
    weight_sentiment:   float = WEIGHT_SENTIMENT,
) -> pd.DataFrame:
    """
    Run the full analysis pipeline on a *list* of symbols and return a single
    ranked summary DataFrame sorted by overall_score descending.

    Args:
        symbols:  List of ticker symbols.
        weight_*: Same weight overrides as analyse().

    Returns:
        DataFrame with one row per symbol, sorted by overall_score descending.
    """
    rows = []
    for sym in symbols:
        try:
            result  = analyse(
                sym,
                weight_fundamental=weight_fundamental,
                weight_technical=weight_technical,
                weight_sentiment=weight_sentiment,
            )
            row = result["summary"].iloc[0].to_dict()
        except Exception as exc:
            row = {
                "symbol":            sym,
                "fundamental_score": None,
                "technical_score":   None,
                "sentiment_score":   None,
                "overall_score":     None,
                "final_signal":      "ERROR",
                "weights_used":      None,
                "errors":            str(exc),
            }
        rows.append(row)

    df = pd.DataFrame(rows)
    # Sort strongest opportunities first
    return df.sort_values("overall_score", ascending=False, na_position="last").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _determine_final_signal(score: float) -> str:
    """Map a 0–100 composite score to a human-readable investment signal."""
    if score >= SIGNAL_THRESHOLDS["STRONG BUY"]: return "STRONG BUY"
    if score >= SIGNAL_THRESHOLDS["BUY"]:        return "BUY"
    if score >= SIGNAL_THRESHOLDS["HOLD"]:       return "HOLD"
    if score >= SIGNAL_THRESHOLDS["AVOID"]:      return "AVOID"
    return "REJECT"


# ---------------------------------------------------------------------------
# Price target engine
# ---------------------------------------------------------------------------

def calculate_price_targets(symbol: str) -> pd.DataFrame:
    """
    Derive conservative, base, and optimistic 12-month price targets for
    *symbol* using up to four independent valuation methods:

    1. **P/E target** – EPS × target multiple (most widely used by analysts).
    2. **P/B target** – Book value per share × target multiple (useful for
       capital-intensive / financial companies).
    3. **P/S target** – Revenue per share × target multiple (helpful for
       growth or pre-earnings stocks).
    4. **Analyst consensus** – yfinance ``targetMeanPrice`` / ``targetLowPrice``
       / ``targetHighPrice`` when available (direct crowd-wisdom anchor).

    Only methods with sufficient underlying data contribute to the final blended
    targets.  Each scenario blends the available method-level estimates using
    equal weights.

    Returns:
        DataFrame with columns:
            method, conservative_target, base_target, optimistic_target
        plus a final ``BLENDED`` row derived from all valid methods.
    """
    from clients.yfinance_client import get_ticker
    ticker = get_ticker(symbol)
    info   = ticker.info

    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    eps           = info.get("trailingEps")
    book_value    = info.get("bookValue")
    revenue_per_share = info.get("revenuePerShare")

    rows: list[dict] = []

    # -- 1. P/E method ----------------------------------------------------
    if eps and eps > 0:
        rows.append({
            "method":              "P/E × EPS",
            "conservative_target": round(PE_TARGET_MULTIPLE_CONSERVATIVE * eps, 2),
            "base_target":         round(PE_TARGET_MULTIPLE_BASE         * eps, 2),
            "optimistic_target":   round(PE_TARGET_MULTIPLE_OPTIMISTIC   * eps, 2),
        })

    # -- 2. P/B method ----------------------------------------------------
    if book_value and book_value > 0:
        rows.append({
            "method":              "P/B × Book Value",
            "conservative_target": round(PB_TARGET_MULTIPLE_CONSERVATIVE * book_value, 2),
            "base_target":         round(PB_TARGET_MULTIPLE_BASE         * book_value, 2),
            "optimistic_target":   round(PB_TARGET_MULTIPLE_OPTIMISTIC   * book_value, 2),
        })

    # -- 3. P/S method ----------------------------------------------------
    if revenue_per_share and revenue_per_share > 0:
        rows.append({
            "method":              "P/S × Revenue/Share",
            "conservative_target": round(PS_TARGET_MULTIPLE_CONSERVATIVE * revenue_per_share, 2),
            "base_target":         round(PS_TARGET_MULTIPLE_BASE         * revenue_per_share, 2),
            "optimistic_target":   round(PS_TARGET_MULTIPLE_OPTIMISTIC   * revenue_per_share, 2),
        })

    # -- 4. Analyst consensus ---------------------------------------------
    analyst_low  = info.get("targetLowPrice")
    analyst_mean = info.get("targetMeanPrice")
    analyst_high = info.get("targetHighPrice")
    if all(v is not None for v in [analyst_low, analyst_mean, analyst_high]):
        rows.append({
            "method":              "Analyst Consensus",
            "conservative_target": round(analyst_low,  2),
            "base_target":         round(analyst_mean, 2),
            "optimistic_target":   round(analyst_high, 2),
        })

    if not rows:
        return pd.DataFrame(columns=["method", "conservative_target", "base_target", "optimistic_target"])

    df = pd.DataFrame(rows)

    # Blended row – simple average across all available methods
    blended = {
        "method":              "BLENDED (avg)",
        "conservative_target": round(df["conservative_target"].mean(), 2),
        "base_target":         round(df["base_target"].mean(),         2),
        "optimistic_target":   round(df["optimistic_target"].mean(),   2),
    }
    df = pd.concat([df, pd.DataFrame([blended])], ignore_index=True)

    # Annotate upside/downside vs current price
    if current_price:
        for col, label in [
            ("conservative_target", "conservative_upside_%"),
            ("base_target",         "base_upside_%"),
            ("optimistic_target",   "optimistic_upside_%"),
        ]:
            df[label] = ((df[col] - current_price) / current_price * 100).round(1)

    df.insert(1, "current_price", current_price)
    return df

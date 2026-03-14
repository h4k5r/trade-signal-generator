"""
Technical analysis module for calculating key technical indicators
from historical price and volume data.

Indicators are computed from yfinance OHLCV data (no external TA library required).
The module mirrors the structure of fundamental.py:
  - get_technical_data()  → (df_values, df_grades, df_signal)
  - calculate_technical_signal()  → weighted score + pipeline status
  - INDICATOR_WEIGHTS  → per-indicator weight dict (documented)
"""
import pandas as pd
import numpy as np
from clients.yfinance_client import get_ticker

# ---------------------------------------------------------------------------
# Weights for each technical indicator used in calculate_technical_signal.
# Higher weight = more influence on the final technical_score.
# Weights are normalised automatically so they need not sum to any fixed total.
# Rationale is documented inline.
# ---------------------------------------------------------------------------
TECHNICAL_INDICATOR_WEIGHTS: dict[str, float] = {
    # --- Trend (total weight: 35) ---
    # Price sitting above its long-term moving averages is the single strongest
    # confirmation that a stock is in a healthy uptrend.
    'price_above_sma20':    4.0,   # Low weight: Short-term noise; useful for timing entries.
    'price_above_sma50':    8.0,   # High weight: The 50-day MA is the most watched trend line by institutions.
    'price_above_sma200':  12.0,   # Highest trend weight: Golden standard for secular bull vs. bear distinction.
    'golden_cross':        11.0,   # High weight: SMA50 > SMA200 is a major long-term bullish regime signal.

    # --- Momentum (total weight: 35) ---
    # Momentum indicators confirm whether buying or selling pressure is dominant.
    'rsi_signal':          10.0,   # High weight: RSI (30-70) avoids both overbought and oversold extremes.
    'macd_signal':         12.0,   # Highest momentum weight: MACD crossovers reliably signal trend shifts.
    'stoch_signal':         7.0,   # Moderate weight: Stochastic is useful but more prone to whipsaws in trending markets.
    'ema_crossover':        6.0,   # Moderate weight: EMA12 > EMA26 confirms near-term momentum.

    # --- Volume (total weight: 15) ---
    # Volume validates price moves; rising price on rising volume is conviction.
    'obv_trend':            8.0,   # High weight: OBV tracks smart-money accumulation/distribution.
    'volume_above_avg':     7.0,   # Moderate weight: Above-average volume confirms breakouts.

    # --- Volatility (total weight: 15) ---
    # Volatility checks guard against entering during chaotic or extended moves.
    'bb_signal':            8.0,   # High weight: Bollinger Band position gauges relative over/under-extension.
    'atr_risk':             7.0,   # Moderate weight: ATR-based risk ensures position sizing is manageable.
}


# ---------------------------------------------------------------------------
# Thresholds  (used by _grade_indicators)
# ---------------------------------------------------------------------------
RSI_OVERSOLD   = 30
RSI_OVERBOUGHT = 70
STOCH_OVERSOLD   = 20
STOCH_OVERBOUGHT = 80


# ---------------------------------------------------------------------------
# Primary entry-point
# ---------------------------------------------------------------------------

def get_technical_data(
    symbol: str,
    period: str = "1y",
    interval: str = "1d",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Compute technical indicators for *symbol* and return three DataFrames.

    Args:
        symbol:   Ticker symbol (e.g. 'AAPL', 'RELIANCE.NS').
        period:   yfinance history period (default '1y').
        interval: yfinance bar interval (default '1d').

    Returns:
        df_values  – symbol + raw indicator values.
        df_grades  – symbol + 'Pass' / 'Fail' / 'N/A' per indicator.
        df_signal  – symbol + technical_score (%) + pipeline_status.
    """
    ticker  = get_ticker(symbol)
    hist    = ticker.history(period=period, interval=interval)

    if hist.empty:
        raise ValueError(f"No historical data returned for '{symbol}'.")

    close   = hist["Close"]
    volume  = hist["Volume"]
    high    = hist["High"]
    low     = hist["Low"]

    # ---- Moving averages ------------------------------------------------
    sma20  = _sma(close, 20)
    sma50  = _sma(close, 50)
    sma200 = _sma(close, 200)
    ema12  = _ema(close, 12)
    ema26  = _ema(close, 26)

    last_close  = float(close.iloc[-1])
    last_sma20  = float(sma20.iloc[-1])  if not pd.isna(sma20.iloc[-1])  else None
    last_sma50  = float(sma50.iloc[-1])  if not pd.isna(sma50.iloc[-1])  else None
    last_sma200 = float(sma200.iloc[-1]) if not pd.isna(sma200.iloc[-1]) else None
    last_ema12  = float(ema12.iloc[-1])  if not pd.isna(ema12.iloc[-1])  else None
    last_ema26  = float(ema26.iloc[-1])  if not pd.isna(ema26.iloc[-1])  else None

    # ---- Momentum -------------------------------------------------------
    rsi_series   = calculate_rsi(close, period=14)
    macd_line, signal_line, macd_hist = calculate_macd(close)
    stoch_k, stoch_d = calculate_stochastic(high, low, close)

    last_rsi         = float(rsi_series.iloc[-1])       if not pd.isna(rsi_series.iloc[-1])    else None
    last_macd        = float(macd_line.iloc[-1])         if not pd.isna(macd_line.iloc[-1])      else None
    last_macd_signal = float(signal_line.iloc[-1])       if not pd.isna(signal_line.iloc[-1])    else None
    last_macd_hist   = float(macd_hist.iloc[-1])         if not pd.isna(macd_hist.iloc[-1])      else None
    last_stoch_k     = float(stoch_k.iloc[-1])           if not pd.isna(stoch_k.iloc[-1])        else None
    last_stoch_d     = float(stoch_d.iloc[-1])           if not pd.isna(stoch_d.iloc[-1])        else None

    # ---- Volume ---------------------------------------------------------
    obv_series    = calculate_obv(close, volume)
    vol_ma20      = volume.rolling(20).mean()
    last_obv      = float(obv_series.iloc[-1])  if not pd.isna(obv_series.iloc[-1])  else None
    obv_slope     = _slope_positive(obv_series, n=10)         # True / False / None
    last_volume   = float(volume.iloc[-1])
    last_vol_ma20 = float(vol_ma20.iloc[-1]) if not pd.isna(vol_ma20.iloc[-1]) else None

    # ---- Volatility / Bollinger Bands -----------------------------------
    bb_upper, bb_mid, bb_lower = calculate_bollinger_bands(close)
    atr_series = calculate_atr(high, low, close)

    last_bb_upper  = float(bb_upper.iloc[-1])  if not pd.isna(bb_upper.iloc[-1])  else None
    last_bb_lower  = float(bb_lower.iloc[-1])  if not pd.isna(bb_lower.iloc[-1])  else None
    last_atr       = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else None
    atr_pct        = (last_atr / last_close * 100) if (last_atr and last_close) else None

    # ---- Build values dict (matching grades keys) ------------------------
    values = {
        "symbol": symbol,
        "last_close": last_close,
        "price_above_sma20": last_sma20,
        "price_above_sma50": last_sma50,
        "price_above_sma200": last_sma200,
        "golden_cross": f"{last_sma50:.2f} / {last_sma200:.2f}" if (last_sma50 is not None and last_sma200 is not None) else "N/A",
        "rsi_signal": last_rsi,
        "macd_signal": last_macd,
        "stoch_signal": last_stoch_k,
        "ema_crossover": f"{last_ema12:.2f} / {last_ema26:.2f}" if (last_ema12 is not None and last_ema26 is not None) else "N/A",
        "obv_trend": "Rising" if obv_slope else ("Falling" if obv_slope is False else "N/A"),
        "volume_above_avg": last_volume,
        "bb_signal": "In Bands" if (last_bb_lower is not None and last_bb_upper is not None and last_bb_lower <= last_close <= last_bb_upper) else "Out of Bands",
        "atr_risk": atr_pct,
    }

    # ---- Grade each indicator -------------------------------------------
    grades = _grade_indicators(
        symbol=symbol,
        last_close=last_close,
        last_sma20=last_sma20,
        last_sma50=last_sma50,
        last_sma200=last_sma200,
        last_ema12=last_ema12,
        last_ema26=last_ema26,
        last_rsi=last_rsi,
        last_macd=last_macd,
        last_macd_signal=last_macd_signal,
        last_stoch_k=last_stoch_k,
        last_stoch_d=last_stoch_d,
        obv_slope=obv_slope,
        last_volume=last_volume,
        last_vol_ma20=last_vol_ma20,
        last_bb_upper=last_bb_upper,
        last_bb_lower=last_bb_lower,
        atr_pct=atr_pct,
    )

    # ---- Replace None with 'N/A' for the values frame ------------------
    final_values = {k: ("N/A" if v is None else v) for k, v in values.items()}

    df_values = pd.DataFrame([final_values])
    df_grades = pd.DataFrame([grades])
    df_signal = calculate_technical_signal(df_grades)

    return df_values, df_grades, df_signal


# ---------------------------------------------------------------------------
# Grading helper
# ---------------------------------------------------------------------------

def _grade_indicators(
    symbol, last_close,
    last_sma20, last_sma50, last_sma200,
    last_ema12, last_ema26,
    last_rsi,
    last_macd, last_macd_signal,
    last_stoch_k, last_stoch_d,
    obv_slope,
    last_volume, last_vol_ma20,
    last_bb_upper, last_bb_lower,
    atr_pct,
) -> dict:
    """Evaluate each indicator and return a grades dict of Pass/Fail/N/A."""

    def na(v):
        """Return 'N/A' when a value is None, else apply the criterion."""
        return v is None

    grades: dict[str, str] = {"symbol": symbol, "last_close": last_close}

    # --- Trend ---
    grades["price_above_sma20"]  = ("N/A" if na(last_sma20)
                                    else "Pass" if last_close > last_sma20   else "Fail")
    grades["price_above_sma50"]  = ("N/A" if na(last_sma50)
                                    else "Pass" if last_close > last_sma50   else "Fail")
    grades["price_above_sma200"] = ("N/A" if na(last_sma200)
                                    else "Pass" if last_close > last_sma200  else "Fail")
    grades["golden_cross"]       = ("N/A" if (na(last_sma50) or na(last_sma200))
                                    else "Pass" if last_sma50 > last_sma200  else "Fail")

    # --- Momentum ---
    # RSI: Pass if 30 ≤ RSI ≤ 70 (not overbought, not capitulating)
    if na(last_rsi):
        grades["rsi_signal"] = "N/A"
    elif RSI_OVERSOLD <= last_rsi <= RSI_OVERBOUGHT:
        grades["rsi_signal"] = "Pass"
    else:
        grades["rsi_signal"] = "Fail"

    # MACD: Pass if MACD line is above signal line (bullish crossover territory)
    grades["macd_signal"]   = ("N/A" if (na(last_macd) or na(last_macd_signal))
                                else "Pass" if last_macd > last_macd_signal  else "Fail")

    # Stochastic: Pass if not overbought and K > D (bullish momentum)
    if na(last_stoch_k) or na(last_stoch_d):
        grades["stoch_signal"] = "N/A"
    elif last_stoch_k > STOCH_OVERBOUGHT:
        grades["stoch_signal"] = "Fail"   # overbought
    elif last_stoch_k < STOCH_OVERSOLD:
        grades["stoch_signal"] = "Fail"   # oversold / capitulating
    else:
        grades["stoch_signal"] = "Pass" if last_stoch_k > last_stoch_d else "Fail"

    # EMA crossover: Fast > Slow → bullish
    grades["ema_crossover"] = ("N/A" if (na(last_ema12) or na(last_ema26))
                                else "Pass" if last_ema12 > last_ema26  else "Fail")

    # --- Volume ---
    # OBV trend: rising OBV means more volume on up-days (accumulation)
    grades["obv_trend"]        = ("N/A" if obv_slope is None
                                  else "Pass" if obv_slope else "Fail")
    grades["volume_above_avg"] = ("N/A" if na(last_vol_ma20)
                                  else "Pass" if last_volume > last_vol_ma20 else "Fail")

    # --- Volatility ---
    # Bollinger Band: Pass if price is within bands (not blown out)
    if na(last_bb_upper) or na(last_bb_lower):
        grades["bb_signal"] = "N/A"
    elif last_bb_lower <= last_close <= last_bb_upper:
        grades["bb_signal"] = "Pass"
    else:
        grades["bb_signal"] = "Fail"

    # ATR as % of price: Pass if < 5 % (manageable daily swing risk)
    grades["atr_risk"] = ("N/A" if na(atr_pct)
                           else "Pass" if atr_pct < 5.0 else "Fail")

    return grades


# ---------------------------------------------------------------------------
# Signal / scoring
# ---------------------------------------------------------------------------

def calculate_technical_signal(
    df_pass_fail: pd.DataFrame,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """
    Calculate a weighted aggregate technical score and pipeline status.

    Args:
        df_pass_fail: DataFrame from get_technical_data containing Pass/Fail/N/A.
        weights: Optional custom weight mapping.  Defaults to TECHNICAL_INDICATOR_WEIGHTS.

    Returns:
        DataFrame with: symbol, technical_score (0–100 %), pipeline_status.

    Scoring:
        N/A indicators are excluded from both the numerator and denominator so
        missing data doesn't unfairly penalise the stock.

    Status thresholds:
        >= 75  →  QUALIFIED  (proceed to final ranking / portfolio inclusion)
        >= 50  →  WATCHLIST  (monitor; wait for improvement)
        < 50   →  REJECT     (technical structure too weak)
    """
    if weights is None:
        weights = TECHNICAL_INDICATOR_WEIGHTS

    def _row_score(row: pd.Series) -> float:
        earned = 0.0
        total  = 0.0
        for indicator, w in weights.items():
            if indicator not in row.index:
                continue
            grade = row[indicator]
            if grade == "N/A":
                continue
            total += w
            if grade == "Pass":
                earned += w
        return (earned / total * 100) if total > 0 else 0.0

    technical_score = df_pass_fail.apply(_row_score, axis=1)

    def determine_status(score: float) -> str:
        if score >= 75: return "QUALIFIED"
        if score >= 50: return "WATCHLIST"
        return "REJECT"

    return pd.DataFrame({
        "symbol":          df_pass_fail["symbol"],
        "technical_score": technical_score,
        "pipeline_status": technical_score.apply(determine_status),
    })


# ---------------------------------------------------------------------------
# Low-level indicator calculations  (pure pandas / numpy — no TA-Lib needed)
# ---------------------------------------------------------------------------

def _sma(series: pd.Series, n: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window=n).mean()


def _ema(series: pd.Series, n: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=n, adjust=False).mean()


def _slope_positive(series: pd.Series, n: int = 10) -> bool | None:
    """Return True if series has a positive slope over the last *n* bars."""
    if len(series) < n:
        return None
    tail = series.dropna().iloc[-n:]
    if len(tail) < 2:
        return None
    return bool(float(tail.iloc[-1]) > float(tail.iloc[0]))


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Relative Strength Index (RSI).

    Momentum oscillator in [0, 100].
    - Below 30 → oversold territory (potential buying opportunity, but also
      could indicate a falling knife).
    - Above 70 → overbought (potential reversal or cooling-off ahead).
    - Best zone for a long entry: 40–60 (healthy trend without excess).
    """
    delta  = close.diff()
    gain   = delta.clip(lower=0)
    loss   = (-delta).clip(lower=0)
    avg_g  = gain.ewm(com=period - 1, adjust=False).mean()
    avg_l  = loss.ewm(com=period - 1, adjust=False).mean()
    rs     = avg_g / avg_l
    return 100 - (100 / (1 + rs))


def calculate_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Moving Average Convergence Divergence (MACD).

    Returns: (macd_line, signal_line, histogram).
    - MACD line above signal line → bullish momentum.
    - Histogram turning from negative to positive → early buy signal.
    - Divergence between price and MACD → possible trend reversal.
    """
    ema_fast   = _ema(close, fast)
    ema_slow   = _ema(close, slow)
    macd_line  = ema_fast - ema_slow
    signal_line = _ema(macd_line, signal)
    histogram   = macd_line - signal_line
    return macd_line, signal_line, histogram


def calculate_stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 14,
    d_period: int = 3,
) -> tuple[pd.Series, pd.Series]:
    """
    Stochastic Oscillator (%K and %D).

    Returns: (%K, %D) both in [0, 100].
    - Below 20 → oversold.
    - Above 80 → overbought.
    - %K crossing above %D from below → bullish signal.
    - Best used in conjunction with trend indicators to avoid false signals.
    """
    lowest_low   = low.rolling(k_period).min()
    highest_high = high.rolling(k_period).max()
    stoch_k = 100 * (close - lowest_low) / (highest_high - lowest_low + 1e-10)
    stoch_d = stoch_k.rolling(d_period).mean()
    return stoch_k, stoch_d


def calculate_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """
    On-Balance Volume (OBV).

    Cumulative volume indicator where days with a higher close add volume and
    days with a lower close subtract it.
    - Rising OBV → institutional accumulation (bullish).
    - Falling OBV → distribution / selling pressure (bearish).
    - OBV diverging from price is an early warning of a reversal.
    """
    direction = np.sign(close.diff()).fillna(0)
    return (direction * volume).cumsum()


def calculate_bollinger_bands(
    close: pd.Series,
    period: int = 20,
    std_dev: float = 2.0,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Bollinger Bands (upper, mid, lower).

    - Price near the upper band → relatively expensive / potentially overbought.
    - Price near the lower band → relatively cheap / potentially oversold.
    - Narrow bands (squeeze) → volatility contraction, often precedes a breakout.
    - Wide bands → high volatility; larger position risk.
    """
    mid   = _sma(close, period)
    sigma = close.rolling(period).std()
    upper = mid + std_dev * sigma
    lower = mid - std_dev * sigma
    return upper, mid, lower


def calculate_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """
    Average True Range (ATR).

    Measures market volatility as the average of the true range over *period* bars.
    - Higher ATR → larger typical daily swings → higher risk per share.
    - Used in this module as ATR % of price (< 5 % = manageable risk).
    - Also useful for setting stop-loss levels (e.g. 2× ATR below entry).
    """
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(com=period - 1, adjust=False).mean()

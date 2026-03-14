# 📈 Stock Analysis

A multi-layered stock analysis tool that combines **fundamental**, **technical**, and **sentiment** analysis into a composite investment signal, visualised via an interactive Streamlit dashboard.

---

> ## ⚠️ DISCLAIMER — READ BEFORE USE
>
> **This project is strictly for educational and research purposes only.**
>
> Nothing in this codebase, dashboard, or any output it produces constitutes financial advice, investment advice, trading advice, or any other form of professional advice. The signals, scores, and price targets generated are the result of automated algorithms and carry **no guarantee of accuracy, completeness, or fitness for any purpose**.
>
> **The creator(s) and contributor(s) of this project accept no liability whatsoever** for any financial loss, damage, or other consequence — direct or indirect — arising from the use, misuse, or reliance on this software or its outputs.
>
> **You trade or invest entirely at your own risk.** Always do your own due diligence and consult a qualified financial professional before making any investment decision.
>
> By using this software you agree that it is provided **"as-is", without warranty of any kind**, express or implied.

---


## Architecture

```
stock-analysis/
├── analysis/
│   ├── fundamental.py   # P/E, ROE, Debt/Equity, margins, etc.
│   ├── technical.py     # SMA/EMA, RSI, MACD, Bollinger Bands, OBV, ATR
│   ├── sentiment.py     # VADER sentiment on yfinance news headlines
│   ├── orchestrator.py  # Combines all three → composite score + price targets
│   └── __init__.py
├── clients/
│   ├── yfinance_client.py
│   └── alpha_vantage_client.py
├── dashboard.py         # Streamlit dashboard
├── main.ipynb           # Jupyter notebook for ad-hoc exploration
└── pyproject.toml
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Python | ≥ 3.12 |
| [uv](https://docs.astral.sh/uv/) | latest |

Install `uv` (if not already installed):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## Setup

### 1. Install dependencies

```bash
uv sync
```

This creates a `.venv` and installs all packages declared in `pyproject.toml` including `yfinance`, `streamlit`, `plotly`, `vaderSentiment`, `pandas`, and more.

### 2. Configure environment variables

Create a `.env` file in the project root (already in `.gitignore`):

```bash
cp .env.example .env   # or create it manually
```

```ini
# .env
ALPHA_VANTAGE_API_KEY=your_key_here   # optional — not used in core pipeline
```

> Fundamental, technical, and sentiment data all fetch from **yfinance** which requires no API key.

---

## Running with Docker

### Option A — Docker Compose (recommended)

```bash
# Build and start
docker compose up --build

# Run in the background
docker compose up -d --build

# Stop
docker compose down
```

### Option B — Plain Docker

```bash
# Build
docker build -t stock-analysis .

# Run (with optional .env for API keys)
docker run --env-file .env -p 8501:8501 stock-analysis
```

Open **http://localhost:8501** in your browser.

---



## Running the Dashboard

```bash
uv run streamlit run dashboard.py
```

Open **http://localhost:8501** in your browser.

### Dashboard Controls (sidebar)

| Control | Description |
|---------|-------------|
| **Ticker Symbol** | Any yfinance-compatible ticker (e.g. `AAPL`, `RELIANCE.NS`, `7203.T`) |
| **Pipeline Weights** | Sliders to control how much weight Fundamental / Technical / Sentiment each carry in the composite score |
| **History Period** | How much price history to use for technical indicators (`3mo` – `2y`) |
| **Max Articles** | Number of news articles to run sentiment analysis on |
| **Display Currency** | Convert all prices into USD, EUR, GBP, INR, JPY, AUD, CAD, SGD, HKD, or CHF (live FX rate via yfinance) |

---

## Using the Analysis Modules Directly

All modules follow the same pattern and return `(df_values, df_grades, df_signal)`.

### Fundamental Analysis

```python
from analysis import get_fundamental_data

df_values, df_grades, df_signal = get_fundamental_data('AAPL')
df_signal   # → fundamental_score (%), pipeline_status
```

### Technical Analysis

```python
from analysis import get_technical_data

df_values, df_grades, df_signal = get_technical_data('AAPL', period='1y')
```

### Sentiment Analysis

```python
from analysis import get_sentiment_data, get_scored_articles

df_values, df_grades, df_signal = get_sentiment_data('AAPL', max_articles=50)
get_scored_articles('AAPL')   # → headline-level VADER scores
```

### Full Orchestrator (single stock)

```python
from analysis import analyse

result = analyse('AAPL')
result['summary']        # composite score + final signal + price targets
result['price_targets']  # Conservative / Base / Optimistic per valuation method
result['fundamental']    # {'values', 'grades', 'signal'}
result['technical']      # {'values', 'grades', 'signal'}
result['sentiment']      # {'values', 'grades', 'signal'}
```

### Batch Analysis (ranked watchlist)

```python
from analysis import analyse_many

df = analyse_many(['AAPL', 'MSFT', 'GOOGL', 'RELIANCE.NS'])
# Returns a DataFrame sorted by overall_score descending
```

---

## Final Signal Thresholds

| Score | Signal |
|-------|--------|
| ≥ 70 | **STRONG BUY** |
| ≥ 55 | **BUY** |
| ≥ 45 | **HOLD** |
| ≥ 30 | **AVOID** |
| < 30  | **REJECT** |

Default pipeline weights: **Fundamental 50% · Technical 30% · Sentiment 20%**

---

## Jupyter Notebook

For interactive exploration, launch Jupyter and open `main.ipynb`:

```bash
uv run jupyter notebook
```

> **Important:** After any changes to the `analysis/` package, restart the Jupyter kernel to reload the updated code (`Kernel → Restart`).

---

## Key Dependencies

| Package | Purpose |
|---------|---------|
| `yfinance` | Market data, news, FX rates |
| `pandas` | Data manipulation |
| `plotly` | Charts (gauges, radar, tables) |
| `streamlit` | Dashboard UI |
| `vaderSentiment` | News headline sentiment scoring |

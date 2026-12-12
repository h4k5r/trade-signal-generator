# DALAL-TERM — Indian Markets Decision & Filings Terminal

A Dockerized, Bloomberg Terminal-inspired news, regulatory, and corporate filings terminal built for **Indian financial markets**.

## Features
- **10 Free Indian Market Sources (Scraped Every 20 Minutes)**:
  - **Exchanges**: NSE Official RSS (Corporate Announcements, Corporate Actions, Board Meetings) & BSE Corporate Announcements API (with direct PDF links).
  - **Regulators**: SEBI Circulars & Enforcement Orders, RBI Press Releases.
  - **Market Media**: Moneycontrol (Markets & Stocks), The Economic Times (Markets), LiveMint (Markets), Business Standard (Markets), CNBC-TV18 (Markets), NDTV Profit (Markets).
- **Live NSE Market Benchmarks**: `NIFTY 50`, `BANKNIFTY`, `INDIA VIX`, `NIFTY IT`, `PHARMA`, `AUTO`, and `MIDCAP 50` via NSE `allIndices`.
- **Decision-Ready Triage**:
  - **Sentiment Tagging**: `POSITIVE`, `NEGATIVE`, and `NEUTRAL` badges and filters.
  - **Impact & Event Classification**: `HIGH` / `MEDIUM` / `LOW` impact triage (`EARNINGS`, `ORDER_WIN`, `REGULATORY`, `BLOCK_DEAL`, `RATING_CALL`, `DIVIDEND_CORP`, `M_AND_A`) with an **Actionable Takeaway** brief.
  - **Symbol Intelligence**: Automatic Indian ticker extraction, clickable **Active Symbols** bar (`GET /api/signals/summary`), and **Recent History** per symbol in the reader pane.
- **Persistent Historical Storage**:
  - SQLite (WAL mode) persisted in Docker volume `terminal_data` (`/data/terminal.db`) with SHA-256 URL deduplication.
  - UI reads strictly from SQLite; container restarts skip re-scraping if a run already succeeded within the 20-minute interval; **Load Older History** paginates through stored records.

## Quick Start

```bash
docker compose up -d --build
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Localhost URLs & API Endpoints
All routes are served through the Nginx frontend on port `3000` (with `/api/*` reverse-proxied to the internal `backend:8000` container):

- **Terminal UI**: `http://localhost:3000`
- **Health & Scheduler**: `GET http://localhost:3000/api/health`
- **News & Filings Wire**: `GET http://localhost:3000/api/news` *(query params: `source`, `category`, `sentiment`, `impact`, `q`, `limit`, `offset`)*
- **Decision Signals & Active Symbols**: `GET http://localhost:3000/api/signals/summary`
- **Source Scrape Status**: `GET http://localhost:3000/api/sources`
- **NSE Market Benchmarks**: `GET http://localhost:3000/api/market/ticker`
- **Manual Scrape Sync**: `POST http://localhost:3000/api/scrape/refresh`

## Configuration
Copy `.env.example` to `.env` if you want to customize the scrape cadence:

```env
SCRAPE_INTERVAL_MINUTES=20
```

## Keyboard Shortcuts
- `/` — Focus command/search filter
- `j` / `k` or `↑` / `↓` — Navigate headlines
- `r` — Force immediate scrape sync

## Running Tests

```bash
docker exec -e PYTHONPATH=/app dalal-term-backend pytest -v /app/tests
```

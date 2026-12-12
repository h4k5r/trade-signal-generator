export interface Article {
  id: number;
  title: string;
  summary: string;
  url: string;
  attachment_url: string;
  source: string;
  category: string;
  ticker: string;
  sentiment: "POSITIVE" | "NEGATIVE" | "NEUTRAL";
  event_type: string;
  impact: "HIGH" | "MEDIUM" | "LOW";
  decision_cue: string;
  published_at: string;
  scraped_at: string;
}

export interface SourceStatus {
  source: string;
  total_articles: number;
  status: "ok" | "error" | "pending";
  items_added: number;
  error_message: string;
  ran_at: string;
}

export interface SchedulerState {
  last_run_at: string | null;
  next_run_at: string | null;
  is_running: boolean;
  auto_sync_enabled: boolean;
  interval_minutes: number;
}

export interface MarketQuote {
  symbol: string;
  label: string;
  price: number;
  change: number;
  change_pct: number;
}

export interface TickerSignal {
  ticker: string;
  total: number;
  positive: number;
  negative: number;
  neutral: number;
  high_impact: number;
  net_score: number;
}

export interface SignalsSummary {
  sentiment_counts: {
    POSITIVE: number;
    NEGATIVE: number;
    NEUTRAL: number;
    HIGH_IMPACT: number;
    TOTAL: number;
  };
  top_tickers: TickerSignal[];
}

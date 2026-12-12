import React, { useEffect, useState } from "react";
import { RefreshCw, Search, Terminal, Zap } from "lucide-react";
import { MarketQuote, SchedulerState, SignalsSummary } from "../types";

interface TopBarProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  searchInputRef: React.RefObject<HTMLInputElement>;
  scheduler: SchedulerState | null;
  isRefreshing: boolean;
  onRefresh: () => void;
  onUpdateAutoSync: (enabled: boolean, intervalMinutes: number) => void;
  quotes: MarketQuote[];
  signals: SignalsSummary | null;
  onQuickTickerFilter: (ticker: string) => void;
}

function formatCountdown(nextRunAt: string | null): string {
  if (!nextRunAt) return "--:--";
  const diffMs = new Date(nextRunAt).getTime() - Date.now();
  if (diffMs <= 0) return "00:00";
  const totalSec = Math.floor(diffMs / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export const TopBar: React.FC<TopBarProps> = ({
  searchQuery,
  onSearchChange,
  searchInputRef,
  scheduler,
  isRefreshing,
  onRefresh,
  onUpdateAutoSync,
  quotes,
  signals,
  onQuickTickerFilter,
}) => {
  const [istClock, setIstClock] = useState("");
  const [countdown, setCountdown] = useState("--:--");

  useEffect(() => {
    const tick = () => {
      const now = new Date();
      setIstClock(
        now.toLocaleTimeString("en-IN", {
          timeZone: "Asia/Kolkata",
          hour12: false,
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      );
      setCountdown(formatCountdown(scheduler?.next_run_at ?? null));
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [scheduler?.next_run_at]);

  const counts = signals?.sentiment_counts;

  return (
    <header className="border-b border-terminal-border bg-terminal-panel select-none">
      {/* Command & Status Row */}
      <div className="flex items-center justify-between gap-3 px-3 py-2 border-b border-terminal-border">
        <div className="flex items-center gap-2.5 shrink-0">
          <div className="flex items-center gap-1.5 bg-terminal-amber text-black px-2 py-0.5 font-mono text-xs font-bold tracking-wider">
            <Terminal className="w-3.5 h-3.5" />
            <span>DALAL-TERM</span>
          </div>
          <span className="font-mono text-[11px] text-terminal-muted hidden sm:inline">
            IND EQUITIES &amp; FILINGS
          </span>
        </div>

        {/* Terminal Command / Filter Bar */}
        <div className="relative flex-1 max-w-xl">
          <Search className="w-3.5 h-3.5 text-terminal-amber absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            ref={searchInputRef}
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="CMD / FILTER: RELIANCE, TCS, DIVIDEND, RESULTS... (press /)"
            className="w-full bg-terminal-bg border border-terminal-border focus:border-terminal-amber outline-none pl-8 pr-12 py-1 font-mono text-xs text-terminal-amber placeholder:text-terminal-muted"
          />
          {searchQuery && (
            <button
              onClick={() => onSearchChange("")}
              className="absolute right-2 top-1/2 -translate-y-1/2 font-mono text-[10px] text-terminal-muted hover:text-terminal-text"
            >
              CLR
            </button>
          )}
        </div>

        {/* Clock, Countdown, Auto Sync & Sync */}
        <div className="flex items-center gap-2.5 shrink-0 font-mono text-xs">
          <div className="hidden md:flex flex-col items-end leading-tight">
            <span className="text-terminal-text tabular-nums">{istClock} IST</span>
            <span className="text-[10px] text-terminal-muted tabular-nums">
              {scheduler?.auto_sync_enabled === false
                ? "AUTO SYNC PAUSED"
                : `NEXT SCRAPE ${countdown}`}
            </span>
          </div>

          <div className="flex items-center border border-terminal-border bg-terminal-bg">
            <button
              onClick={() =>
                onUpdateAutoSync(
                  !(scheduler?.auto_sync_enabled ?? true),
                  scheduler?.interval_minutes ?? 20
                )
              }
              title="Toggle scheduled background auto-sync"
              className={`px-2 py-1 text-[11px] font-bold transition-colors ${
                scheduler?.auto_sync_enabled ?? true
                  ? "text-terminal-green bg-terminal-green/10 hover:bg-terminal-green/20"
                  : "text-terminal-red bg-terminal-red/10 hover:bg-terminal-red/20"
              }`}
            >
              AUTO:{scheduler?.auto_sync_enabled ?? true ? "ON" : "OFF"}
            </button>
            <select
              value={scheduler?.interval_minutes ?? 20}
              onChange={(e) =>
                onUpdateAutoSync(
                  scheduler?.auto_sync_enabled ?? true,
                  Number(e.target.value)
                )
              }
              title="Auto-sync interval"
              className="bg-terminal-bg text-terminal-amber text-[11px] px-1.5 py-1 border-l border-terminal-border outline-none cursor-pointer"
            >
              {[5, 10, 15, 20, 30, 60].map((m) => (
                <option key={m} value={m}>
                  {m}m
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={onRefresh}
            disabled={isRefreshing || scheduler?.is_running}
            title="Force scrape now (r)"
            className="flex items-center gap-1.5 px-2.5 py-1 border border-terminal-amber/60 bg-terminal-amber/10 text-terminal-amber hover:bg-terminal-amber hover:text-black transition-colors disabled:opacity-50 text-xs font-semibold"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${isRefreshing || scheduler?.is_running ? "animate-spin" : ""}`}
            />
            <span>{isRefreshing || scheduler?.is_running ? "SYNCING" : "SYNC"}</span>
          </button>
        </div>
      </div>

      {/* Live NSE Market Ticker Strip */}
      <div className="flex items-center gap-5 px-3 py-1 bg-terminal-bg border-b border-terminal-border/60 overflow-x-auto font-mono text-[11px] tabular-nums">
        <span className="text-terminal-amber font-bold shrink-0">NSE MKT</span>
        {quotes.length === 0 ? (
          <span className="text-terminal-muted">Loading NSE market benchmarks...</span>
        ) : (
          quotes.map((q) => {
            const up = q.change_pct >= 0;
            return (
              <div key={q.symbol} className="flex items-center gap-1.5 shrink-0">
                <span className="text-terminal-text font-semibold">{q.label}</span>
                <span className="text-gray-300">{q.price.toLocaleString("en-IN")}</span>
                <span className={up ? "text-terminal-green" : "text-terminal-red"}>
                  {up ? "▲" : "▼"} {up ? "+" : ""}
                  {q.change_pct.toFixed(2)}%
                </span>
              </div>
            );
          })
        )}
      </div>

      {/* Decision Signals & Active Symbols Strip */}
      {counts && (
        <div className="flex items-center justify-between gap-4 px-3 py-1 bg-terminal-panel/80 overflow-x-auto font-mono text-[11px] tabular-nums">
          <div className="flex items-center gap-3 shrink-0">
            <span className="text-terminal-amber font-bold">SIGNALS</span>
            <span className="text-terminal-green">▲ POS {counts.POSITIVE}</span>
            <span className="text-terminal-red">▼ NEG {counts.NEGATIVE}</span>
            <span className="text-terminal-muted">● NEU {counts.NEUTRAL}</span>
            <span className="flex items-center gap-1 text-amber-300">
              <Zap className="w-3 h-3" />
              HIGH {counts.HIGH_IMPACT}
            </span>
          </div>

          {signals?.top_tickers && signals.top_tickers.length > 0 && (
            <div className="flex items-center gap-1.5 shrink-0">
              <span className="text-terminal-muted mr-1">ACTIVE:</span>
              {signals.top_tickers.slice(0, 8).map((t) => {
                const active = searchQuery.toUpperCase() === t.ticker;
                const tone =
                  t.net_score > 0
                    ? "text-terminal-green border-terminal-green/40"
                    : t.net_score < 0
                    ? "text-terminal-red border-terminal-red/40"
                    : "text-gray-300 border-terminal-border";
                return (
                  <button
                    key={t.ticker}
                    onClick={() => onQuickTickerFilter(active ? "" : t.ticker)}
                    title={`${t.ticker}: ${t.total} items (${t.positive} pos, ${t.negative} neg, ${t.high_impact} high-impact)`}
                    className={`px-1.5 py-0.5 border text-[10px] transition-colors ${
                      active
                        ? "bg-terminal-amber text-black border-terminal-amber font-bold"
                        : `bg-terminal-bg hover:bg-terminal-elevated ${tone}`
                    }`}
                  >
                    {t.ticker} {t.net_score > 0 ? `+${t.net_score}` : t.net_score < 0 ? t.net_score : `(${t.total})`}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </header>
  );
};

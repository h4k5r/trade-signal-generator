import React from "react";
import { FileText, Zap } from "lucide-react";
import { Article } from "../types";

interface NewsWireProps {
  articles: Article[];
  total: number;
  selectedId: number | null;
  onSelect: (article: Article) => void;
  onLoadMore: () => void;
  loading: boolean;
  loadingMore: boolean;
}

const SENTIMENT_BADGE: Record<string, { label: string; cls: string }> = {
  POSITIVE: {
    label: "▲ POS",
    cls: "text-terminal-green border-terminal-green/40 bg-terminal-green/10",
  },
  NEGATIVE: {
    label: "▼ NEG",
    cls: "text-terminal-red border-terminal-red/40 bg-terminal-red/10",
  },
  NEUTRAL: {
    label: "● NEU",
    cls: "text-terminal-muted border-terminal-border bg-terminal-panel",
  },
};

const SOURCE_BADGE: Record<string, string> = {
  NSE: "text-terminal-amber border-terminal-amber/40 bg-terminal-amber/10",
  BSE: "text-cyan-400 border-cyan-400/40 bg-cyan-400/10",
  SEBI: "text-rose-400 border-rose-400/40 bg-rose-400/10",
  RBI: "text-violet-400 border-violet-400/40 bg-violet-400/10",
  MONEYCONTROL: "text-emerald-400 border-emerald-400/40 bg-emerald-400/10",
  ET: "text-orange-400 border-orange-400/40 bg-orange-400/10",
  LIVEMINT: "text-sky-400 border-sky-400/40 bg-sky-400/10",
  BIZSTD: "text-yellow-300 border-yellow-300/40 bg-yellow-300/10",
  CNBCTV18: "text-teal-300 border-teal-300/40 bg-teal-300/10",
  NDTVPROFIT: "text-indigo-300 border-indigo-300/40 bg-indigo-300/10",
};

function formatIstTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "--:--";
  return d.toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatIstDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
  });
}

export const NewsWire: React.FC<NewsWireProps> = ({
  articles,
  total,
  selectedId,
  onSelect,
  onLoadMore,
  loading,
  loadingMore,
}) => {
  return (
    <section className="flex-1 min-w-0 border-r border-terminal-border bg-terminal-bg flex flex-col overflow-hidden">
      <div className="px-3 py-1.5 border-b border-terminal-border bg-terminal-panel flex items-center justify-between font-mono text-[11px]">
        <span className="text-terminal-amber font-bold tracking-wider">
          TOP WIRE // {articles.length} OF {total} STORED
        </span>
        <span className="text-terminal-muted">IST TIME</span>
      </div>

      <div className="flex-1 overflow-y-auto divide-y divide-terminal-border/60">
        {loading && articles.length === 0 ? (
          <div className="p-6 font-mono text-xs text-terminal-muted">
            Initializing Indian market feeds...
          </div>
        ) : articles.length === 0 ? (
          <div className="p-6 font-mono text-xs text-terminal-muted">
            No headlines match your current filter. Try clearing the search or clicking SYNC.
          </div>
        ) : (
          <>
            {articles.map((item) => {
              const selected = item.id === selectedId;
              const badgeCls =
                SOURCE_BADGE[item.source] || "text-gray-300 border-gray-600 bg-gray-800/40";
              const sent = SENTIMENT_BADGE[item.sentiment] || SENTIMENT_BADGE.NEUTRAL;
              return (
                <div
                  key={item.id}
                  onClick={() => onSelect(item)}
                  className={`px-3 py-2 cursor-pointer transition-colors flex items-start gap-2.5 ${
                    selected
                      ? "bg-terminal-amber/15 border-l-2 border-terminal-amber"
                      : "hover:bg-terminal-panel/80 border-l-2 border-transparent"
                  }`}
                >
                  <div className="font-mono text-[11px] tabular-nums text-terminal-muted shrink-0 w-12 leading-tight pt-0.5">
                    <div className="text-gray-300">{formatIstTime(item.published_at)}</div>
                    <div className="text-[10px]">{formatIstDate(item.published_at)}</div>
                  </div>

                  <span
                    className={`font-mono text-[10px] px-1.5 py-0.5 border shrink-0 mt-0.5 w-20 text-center truncate ${badgeCls}`}
                  >
                    {item.source === "MONEYCONTROL" ? "MC" : item.source}
                  </span>

                  <span
                    className={`font-mono text-[10px] px-1.5 py-0.5 border shrink-0 mt-0.5 w-14 text-center ${sent.cls}`}
                  >
                    {sent.label}
                  </span>

                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      {item.impact === "HIGH" && (
                        <span
                          title="High-impact catalyst"
                          className="inline-flex items-center gap-0.5 font-mono text-[10px] font-bold text-amber-300 bg-amber-500/15 border border-amber-500/40 px-1 shrink-0"
                        >
                          <Zap className="w-2.5 h-2.5" />
                          HIGH
                        </span>
                      )}
                      {item.ticker && (
                        <span className="font-mono text-[10px] font-bold text-terminal-amber bg-terminal-elevated px-1 shrink-0">
                          {item.ticker}
                        </span>
                      )}
                      {item.attachment_url && (
                        <FileText className="w-3 h-3 text-cyan-400 shrink-0" />
                      )}
                      <h3
                        className={`text-xs leading-snug line-clamp-2 ${
                          selected ? "text-white font-semibold" : "text-gray-200"
                        }`}
                      >
                        {item.title}
                      </h3>
                    </div>
                  </div>
                </div>
              );
            })}

            {articles.length < total && (
              <div className="p-3 flex justify-center bg-terminal-panel/40">
                <button
                  onClick={onLoadMore}
                  disabled={loadingMore}
                  className="px-4 py-1.5 border border-terminal-amber/50 bg-terminal-amber/10 text-terminal-amber font-mono text-xs font-semibold hover:bg-terminal-amber hover:text-black transition-colors disabled:opacity-50"
                >
                  {loadingMore
                    ? "LOADING HISTORICAL RECORDS..."
                    : `LOAD OLDER HISTORY (${total - articles.length} MORE IN DB)`}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
};

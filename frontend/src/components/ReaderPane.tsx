import React, { useEffect, useState } from "react";
import { ExternalLink, FileText, Filter, Zap } from "lucide-react";
import { Article } from "../types";

interface ReaderPaneProps {
  article: Article | null;
  onFilterByTicker: (ticker: string) => void;
  onSelectArticle: (article: Article) => void;
}

export const ReaderPane: React.FC<ReaderPaneProps> = ({
  article,
  onFilterByTicker,
  onSelectArticle,
}) => {
  const [related, setRelated] = useState<Article[]>([]);

  useEffect(() => {
    if (!article?.ticker) {
      setRelated([]);
      return;
    }
    let cancelled = false;
    fetch(`/api/news?q=${encodeURIComponent(article.ticker)}&limit=6`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data?.items) {
          setRelated(data.items.filter((a: Article) => a.id !== article.id).slice(0, 4));
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [article?.id, article?.ticker]);

  if (!article) {
    return (
      <aside className="w-96 xl:w-[440px] shrink-0 bg-terminal-panel hidden lg:flex items-center justify-center p-6 font-mono text-xs text-terminal-muted">
        Select a headline from the wire to inspect the decision brief, exchange PDF, and symbol history.
      </aside>
    );
  }

  const istFull = new Date(article.published_at).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "medium",
    hour12: false,
  });

  return (
    <aside className="w-96 xl:w-[440px] shrink-0 bg-terminal-panel hidden lg:flex flex-col overflow-hidden">
      <div className="px-4 py-1.5 border-b border-terminal-border flex items-center justify-between font-mono text-[11px]">
        <span className="text-terminal-amber font-bold">DECISION READER</span>
        <span className="text-terminal-muted">{article.event_type}</span>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
          <span className="px-2 py-0.5 bg-terminal-amber text-black font-bold">
            {article.source}
          </span>
          <span
            className={`px-2 py-0.5 border font-semibold ${
              article.sentiment === "POSITIVE"
                ? "border-terminal-green/50 text-terminal-green bg-terminal-green/10"
                : article.sentiment === "NEGATIVE"
                ? "border-terminal-red/50 text-terminal-red bg-terminal-red/10"
                : "border-terminal-border text-terminal-muted"
            }`}
          >
            {article.sentiment === "POSITIVE"
              ? "▲ POSITIVE"
              : article.sentiment === "NEGATIVE"
              ? "▼ NEGATIVE"
              : "● NEUTRAL"}
          </span>
          {article.impact === "HIGH" && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 border border-amber-500/50 text-amber-300 bg-amber-500/15 font-bold">
              <Zap className="w-3 h-3" />
              HIGH IMPACT
            </span>
          )}
          {article.ticker && (
            <button
              onClick={() => onFilterByTicker(article.ticker)}
              title={`Filter wire by ${article.ticker}`}
              className="inline-flex items-center gap-1 px-2 py-0.5 border border-terminal-amber/60 text-terminal-amber hover:bg-terminal-amber hover:text-black transition-colors font-bold"
            >
              <Filter className="w-3 h-3" />
              {article.ticker}
            </button>
          )}
        </div>

        <div className="font-mono text-[11px] text-terminal-muted tabular-nums">
          {istFull} IST
        </div>

        <h2 className="text-base font-semibold text-white leading-snug">
          {article.title}
        </h2>

        {article.decision_cue && (
          <div className="p-3 border border-terminal-amber/40 bg-terminal-bg font-mono text-xs space-y-1">
            <div className="text-[10px] tracking-widest text-terminal-amber font-bold">
              ACTIONABLE TAKEAWAY
            </div>
            <div className="text-gray-200 leading-relaxed">{article.decision_cue}</div>
          </div>
        )}

        <div className="border-t border-terminal-border pt-3 text-sm text-gray-300 leading-relaxed whitespace-pre-line">
          {article.summary || "No summary text provided by feed. Open the source link below."}
        </div>

        <div className="pt-3 border-t border-terminal-border flex flex-wrap gap-2">
          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-terminal-amber text-black font-mono text-xs font-bold hover:bg-amber-400 transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>OPEN SOURCE</span>
          </a>

          {article.attachment_url && (
            <a
              href={article.attachment_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-cyan-400/60 text-cyan-300 bg-cyan-400/10 font-mono text-xs font-semibold hover:bg-cyan-400/20 transition-colors"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>EXCHANGE PDF</span>
            </a>
          )}
        </div>

        {article.ticker && related.length > 0 && (
          <div className="pt-4 border-t border-terminal-border space-y-2">
            <div className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold">
              RECENT HISTORY FOR {article.ticker}
            </div>
            <div className="space-y-1.5">
              {related.map((rel) => (
                <button
                  key={rel.id}
                  onClick={() => onSelectArticle(rel)}
                  className="w-full text-left p-2 bg-terminal-bg border border-terminal-border hover:border-terminal-amber/60 transition-colors"
                >
                  <div className="flex items-center justify-between font-mono text-[10px] mb-1">
                    <span className="text-terminal-muted">{rel.source}</span>
                    <span
                      className={
                        rel.sentiment === "POSITIVE"
                          ? "text-terminal-green"
                          : rel.sentiment === "NEGATIVE"
                          ? "text-terminal-red"
                          : "text-terminal-muted"
                      }
                    >
                      {rel.sentiment}
                    </span>
                  </div>
                  <div className="text-xs text-gray-200 line-clamp-2">{rel.title}</div>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
};

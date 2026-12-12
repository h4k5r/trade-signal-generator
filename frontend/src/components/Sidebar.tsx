import React from "react";
import { SourceStatus } from "../types";

interface SidebarProps {
  selectedSources: string[];
  onToggleSource: (source: string) => void;
  onSetSources: (sources: string[]) => void;
  selectedCategory: string;
  onSelectCategory: (cat: string) => void;
  selectedSentiment: string;
  onSelectSentiment: (sent: string) => void;
  selectedImpact: string;
  onSelectImpact: (impact: string) => void;
  sinceIso: string;
  onChangeSince: (iso: string) => void;
  onBackfill: () => void;
  isRefreshing: boolean;
  sources: SourceStatus[];
}

const SOURCE_LABELS: Record<string, string> = {
  ALL: "ALL WIRE",
  NSE: "NSE FILINGS",
  BSE: "BSE FILINGS",
  SEBI: "SEBI REGULATORY",
  RBI: "RBI POLICY",
  MONEYCONTROL: "MONEYCONTROL",
  ET: "ECONOMIC TIMES",
  LIVEMINT: "LIVEMINT",
  BIZSTD: "BUSINESS STD",
  CNBCTV18: "CNBC-TV18",
  NDTVPROFIT: "NDTV PROFIT",
};

const CATEGORIES = [
  { id: "ALL", label: "ALL CATEGORIES" },
  { id: "FILINGS", label: "EXCHANGE FILINGS" },
  { id: "CORP_ACTION", label: "CORP ACTIONS / BOARD" },
  { id: "REGULATORY", label: "SEBI / RBI POLICY" },
  { id: "MARKETS", label: "MARKETS & STOCKS" },
];

const SENTIMENTS = [
  { id: "ALL", label: "ALL SENTIMENT", cls: "text-gray-300" },
  { id: "POSITIVE", label: "▲ POSITIVE", cls: "text-terminal-green" },
  { id: "NEGATIVE", label: "▼ NEGATIVE", cls: "text-terminal-red" },
  { id: "NEUTRAL", label: "● NEUTRAL", cls: "text-terminal-muted" },
];

const IMPACTS = [
  { id: "ALL", label: "ALL IMPACT" },
  { id: "HIGH", label: "⚡ HIGH IMPACT ONLY" },
  { id: "MEDIUM", label: "MEDIUM IMPACT" },
];

export const Sidebar: React.FC<SidebarProps> = ({
  selectedSources,
  onToggleSource,
  onSetSources,
  selectedCategory,
  onSelectCategory,
  selectedSentiment,
  onSelectSentiment,
  selectedImpact,
  onSelectImpact,
  sinceIso,
  onChangeSince,
  onBackfill,
  isRefreshing,
  sources,
}) => {
  const totalCount = sources.reduce((acc, s) => acc + s.total_articles, 0);

  const toLocalInputVal = (iso: string) => {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
      d.getHours()
    )}:${pad(d.getMinutes())}`;
  };

  const applyPresetHours = (hours: number) => {
    const d = new Date(Date.now() - hours * 3600_000);
    onChangeSince(d.toISOString());
  };

  const applyToday = () => {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    onChangeSince(d.toISOString());
  };

  return (
    <aside className="w-56 shrink-0 border-r border-terminal-border bg-terminal-panel flex flex-col justify-between overflow-y-auto select-none">
      <div>
        <div className="px-3 py-2 border-b border-terminal-border">
          <div className="flex items-center justify-between mb-1.5">
            <span className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold">
              SOURCES {selectedSources.length > 0 ? `(${selectedSources.length})` : ""}
            </span>
            <button
              onClick={() => onSetSources(["NSE", "BSE", "SEBI", "RBI"])}
              title="Select only official exchange & regulator feeds"
              className="font-mono text-[9px] px-1.5 py-0.5 border border-terminal-amber/50 text-terminal-amber hover:bg-terminal-amber hover:text-black transition-colors"
            >
              PRIMARY
            </button>
          </div>
          <div className="space-y-0.5">
            <button
              onClick={() => onSetSources([])}
              className={`w-full flex items-center justify-between px-2 py-1.5 font-mono text-xs transition-colors ${
                selectedSources.length === 0
                  ? "bg-terminal-amber text-black font-bold"
                  : "text-terminal-text hover:bg-terminal-elevated"
              }`}
            >
              <span>{SOURCE_LABELS.ALL}</span>
              <span className="tabular-nums opacity-80">{totalCount}</span>
            </button>

            {sources.map((s) => {
              const active = selectedSources.includes(s.source);
              const dotColor =
                s.status === "ok"
                  ? "bg-terminal-green"
                  : s.status === "error"
                  ? "bg-terminal-red"
                  : "bg-terminal-amber";
              return (
                <button
                  key={s.source}
                  onClick={() => onToggleSource(s.source)}
                  title={s.error_message || `Last run: ${s.ran_at || "pending"}`}
                  className={`w-full flex items-center justify-between px-2 py-1.5 font-mono text-xs transition-colors ${
                    active
                      ? "bg-terminal-amber/20 text-terminal-amber border-l-2 border-terminal-amber font-semibold"
                      : "text-terminal-text hover:bg-terminal-elevated"
                  }`}
                >
                  <span className="flex items-center gap-1.5 truncate">
                    <span className="text-[10px] opacity-80 shrink-0">
                      {active ? "[x]" : "[ ]"}
                    </span>
                    <span
                      className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor}`}
                    />
                    <span className="truncate">{SOURCE_LABELS[s.source] || s.source}</span>
                  </span>
                  <span className="tabular-nums opacity-80">{s.total_articles}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="px-3 py-2 border-b border-terminal-border">
          <div className="flex items-center justify-between mb-1.5">
            <span className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold">
              START TIME
            </span>
            <button
              onClick={() => onChangeSince("")}
              className={`font-mono text-[9px] px-1.5 py-0.5 border transition-colors ${
                !sinceIso
                  ? "bg-terminal-amber text-black border-terminal-amber font-bold"
                  : "border-terminal-amber/50 text-terminal-amber hover:bg-terminal-amber hover:text-black"
              }`}
            >
              NOW
            </button>
          </div>

          <div className="grid grid-cols-4 gap-1 mb-1.5 font-mono text-[10px]">
            <button
              onClick={() => applyPresetHours(1)}
              className="py-0.5 bg-terminal-bg border border-terminal-border hover:border-terminal-amber text-gray-300"
            >
              1H
            </button>
            <button
              onClick={applyToday}
              className="py-0.5 bg-terminal-bg border border-terminal-border hover:border-terminal-amber text-gray-300"
            >
              TODAY
            </button>
            <button
              onClick={() => applyPresetHours(24)}
              className="py-0.5 bg-terminal-bg border border-terminal-border hover:border-terminal-amber text-gray-300"
            >
              24H
            </button>
            <button
              onClick={() => applyPresetHours(24 * 7)}
              className="py-0.5 bg-terminal-bg border border-terminal-border hover:border-terminal-amber text-gray-300"
            >
              7D
            </button>
          </div>

          <input
            type="datetime-local"
            value={toLocalInputVal(sinceIso)}
            onChange={(e) => {
              const val = e.target.value;
              if (!val) {
                onChangeSince("");
              } else {
                const parsed = new Date(val);
                if (!Number.isNaN(parsed.getTime())) {
                  onChangeSince(parsed.toISOString());
                }
              }
            }}
            className="w-full bg-terminal-bg border border-terminal-border focus:border-terminal-amber outline-none px-1.5 py-1 font-mono text-[10px] text-terminal-amber mb-1.5"
          />

          {sinceIso && (
            <button
              onClick={onBackfill}
              disabled={isRefreshing}
              className="w-full py-1 border border-terminal-amber/60 bg-terminal-amber/10 text-terminal-amber hover:bg-terminal-amber hover:text-black font-mono text-[10px] font-semibold transition-colors disabled:opacity-50"
            >
              {isRefreshing ? "FETCHING HISTORY..." : "FETCH PREVIOUS DATA"}
            </button>
          )}
        </div>

        <div className="px-3 py-2 border-b border-terminal-border">
          <div className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold mb-1.5">
            IMPACT TRIAGE
          </div>
          <div className="space-y-0.5">
            {IMPACTS.map((imp) => {
              const active = selectedImpact === imp.id;
              return (
                <button
                  key={imp.id}
                  onClick={() => onSelectImpact(imp.id)}
                  className={`w-full text-left px-2 py-1 font-mono text-[11px] transition-colors ${
                    active
                      ? "bg-terminal-elevated text-amber-300 border-l-2 border-terminal-amber font-semibold"
                      : "text-gray-400 hover:bg-terminal-elevated hover:text-terminal-text"
                  }`}
                >
                  {imp.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="px-3 py-2 border-b border-terminal-border">
          <div className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold mb-1.5">
            SENTIMENT
          </div>
          <div className="space-y-0.5">
            {SENTIMENTS.map((sent) => {
              const active = selectedSentiment === sent.id;
              return (
                <button
                  key={sent.id}
                  onClick={() => onSelectSentiment(sent.id)}
                  className={`w-full text-left px-2 py-1 font-mono text-[11px] transition-colors ${
                    active
                      ? "bg-terminal-elevated border-l-2 border-terminal-amber font-semibold " + sent.cls
                      : "text-gray-400 hover:bg-terminal-elevated " + sent.cls
                  }`}
                >
                  {sent.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="px-3 py-2">
          <div className="font-mono text-[10px] tracking-widest text-terminal-amber font-bold mb-1.5">
            CATEGORIES
          </div>
          <div className="space-y-0.5">
            {CATEGORIES.map((cat) => {
              const active = selectedCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  onClick={() => onSelectCategory(cat.id)}
                  className={`w-full text-left px-2 py-1 font-mono text-[11px] transition-colors ${
                    active
                      ? "bg-terminal-elevated text-terminal-amber border-l-2 border-terminal-amber font-semibold"
                      : "text-gray-400 hover:bg-terminal-elevated hover:text-terminal-text"
                  }`}
                >
                  {cat.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="p-3 border-t border-terminal-border font-mono text-[10px] text-terminal-muted space-y-1">
        <div className="text-terminal-amber font-semibold">HOTKEYS</div>
        <div>[↑/↓ or j/k] Navigate wire</div>
        <div>[/] Focus filter bar</div>
        <div>[r] Force 20m sync now</div>
      </div>
    </aside>
  );
};

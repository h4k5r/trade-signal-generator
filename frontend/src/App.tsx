import React, { useCallback, useEffect, useRef, useState } from "react";
import { NewsWire } from "./components/NewsWire";
import { ReaderPane } from "./components/ReaderPane";
import { Sidebar } from "./components/Sidebar";
import { TopBar } from "./components/TopBar";
import {
  Article,
  MarketQuote,
  SchedulerState,
  SignalsSummary,
  SourceStatus,
} from "./types";

const PAGE_SIZE = 100;

export function App() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [total, setTotal] = useState(0);
  const [sources, setSources] = useState<SourceStatus[]>([]);
  const [scheduler, setScheduler] = useState<SchedulerState | null>(null);
  const [quotes, setQuotes] = useState<MarketQuote[]>([]);
  const [signals, setSignals] = useState<SignalsSummary | null>(null);

  const [selectedSources, setSelectedSources] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState("ALL");
  const [selectedSentiment, setSelectedSentiment] = useState("ALL");
  const [selectedImpact, setSelectedImpact] = useState("ALL");
  const [sinceIso, setSinceIso] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedArticle, setSelectedArticle] = useState<Article | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const searchInputRef = useRef<HTMLInputElement>(null);

  const buildParams = useCallback(
    (offset: number) => {
      const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        offset: String(offset),
      });
      if (selectedSources.length > 0) params.set("source", selectedSources.join(","));
      if (selectedCategory !== "ALL") params.set("category", selectedCategory);
      if (selectedSentiment !== "ALL") params.set("sentiment", selectedSentiment);
      if (selectedImpact !== "ALL") params.set("impact", selectedImpact);
      if (sinceIso) params.set("since", sinceIso);
      if (searchQuery.trim()) params.set("q", searchQuery.trim());
      return params;
    },
    [selectedSources, selectedCategory, selectedSentiment, selectedImpact, sinceIso, searchQuery]
  );

  const fetchData = useCallback(async () => {
    try {
      const params = buildParams(0);
      const [newsRes, srcRes, mktRes, sigRes] = await Promise.all([
        fetch(`/api/news?${params.toString()}`),
        fetch("/api/sources"),
        fetch("/api/market/ticker"),
        fetch("/api/signals/summary"),
      ]);

      if (newsRes.ok) {
        const newsData = await newsRes.json();
        setArticles(newsData.items || []);
        setTotal(newsData.total ?? (newsData.items?.length || 0));
        setScheduler(newsData.scheduler || null);
        setSelectedArticle((prev) => {
          if (!newsData.items?.length) return null;
          if (prev && newsData.items.some((a: Article) => a.id === prev.id)) return prev;
          return newsData.items[0];
        });
      }
      if (srcRes.ok) {
        const srcData = await srcRes.json();
        setSources(srcData.sources || []);
      }
      if (mktRes.ok) {
        const mktData = await mktRes.json();
        setQuotes(mktData.quotes || []);
      }
      if (sigRes.ok) {
        const sigData = await sigRes.json();
        setSignals(sigData);
      }
    } finally {
      setLoading(false);
    }
  }, [buildParams]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  useEffect(() => {
    const id = setInterval(fetchData, 60_000);
    return () => clearInterval(id);
  }, [fetchData]);

  const handleLoadMore = useCallback(async () => {
    setLoadingMore(true);
    try {
      const params = buildParams(articles.length);
      const res = await fetch(`/api/news?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setArticles((prev) => [...prev, ...(data.items || [])]);
        setTotal(data.total ?? total);
      }
    } finally {
      setLoadingMore(false);
    }
  }, [articles.length, buildParams, total]);

  const handleManualRefresh = useCallback(async (overrideSince?: string) => {
    setIsRefreshing(true);
    try {
      const targetSince = overrideSince !== undefined ? overrideSince : sinceIso;
      const qs = targetSince ? `?since=${encodeURIComponent(targetSince)}` : "";
      await fetch(`/api/scrape/refresh${qs}`, { method: "POST" });
      await fetchData();
    } finally {
      setIsRefreshing(false);
    }
  }, [fetchData, sinceIso]);

  const handleUpdateAutoSync = useCallback(
    async (enabled: boolean, intervalMinutes: number) => {
      const res = await fetch("/api/scrape/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled, interval_minutes: intervalMinutes }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.scheduler) setScheduler(data.scheduler);
      }
    },
    []
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") {
        if (e.key === "Escape") {
          (e.target as HTMLElement).blur();
        }
        return;
      }

      if (e.key === "/") {
        e.preventDefault();
        searchInputRef.current?.focus();
      } else if (e.key === "r") {
        e.preventDefault();
        handleManualRefresh();
      } else if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        if (!articles.length) return;
        const idx = articles.findIndex((a) => a.id === selectedArticle?.id);
        const next = articles[Math.min(idx + 1, articles.length - 1)];
        if (next) setSelectedArticle(next);
      } else if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!articles.length) return;
        const idx = articles.findIndex((a) => a.id === selectedArticle?.id);
        const prev = articles[Math.max(idx - 1, 0)];
        if (prev) setSelectedArticle(prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [articles, selectedArticle, handleManualRefresh]);

  const handleToggleSource = useCallback((source: string) => {
    setSelectedSources((prev) =>
      prev.includes(source) ? prev.filter((s) => s !== source) : [...prev, source]
    );
  }, []);

  return (
    <div className="h-screen w-screen flex flex-col bg-terminal-bg text-terminal-text overflow-hidden">
      <TopBar
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        searchInputRef={searchInputRef}
        scheduler={scheduler}
        isRefreshing={isRefreshing}
        onRefresh={() => handleManualRefresh()}
        onUpdateAutoSync={handleUpdateAutoSync}
        quotes={quotes}
        signals={signals}
        onQuickTickerFilter={setSearchQuery}
      />
      <main className="flex-1 flex min-h-0 overflow-hidden">
        <Sidebar
          selectedSources={selectedSources}
          onToggleSource={handleToggleSource}
          onSetSources={setSelectedSources}
          selectedCategory={selectedCategory}
          onSelectCategory={setSelectedCategory}
          selectedSentiment={selectedSentiment}
          onSelectSentiment={setSelectedSentiment}
          selectedImpact={selectedImpact}
          onSelectImpact={setSelectedImpact}
          sinceIso={sinceIso}
          onChangeSince={setSinceIso}
          onBackfill={() => handleManualRefresh(sinceIso)}
          isRefreshing={isRefreshing}
          sources={sources}
        />
        <NewsWire
          articles={articles}
          total={total}
          selectedId={selectedArticle?.id ?? null}
          onSelect={setSelectedArticle}
          onLoadMore={handleLoadMore}
          loading={loading}
          loadingMore={loadingMore}
        />
        <ReaderPane
          article={selectedArticle}
          onFilterByTicker={setSearchQuery}
          onSelectArticle={setSelectedArticle}
        />
      </main>
    </div>
  );
}

export default App;

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import AllocationChart from "./AllocationChart";
import HoldingDialog from "./HoldingDialogs";
import LoadingMark from "./LoadingMark";
import PortfolioDialog from "./PortfolioDialog";
import { listHoldings, listPortfolios } from "./api";
import { authEnabled, signOut } from "./auth";
import { formatMoney, formatUpdatedAt, portfolioValue } from "./portfolio";
import type { Holding, Portfolio, QuoteStatus } from "./types";
import logo from "./assets/foliolo-logo-icon.png";
import bannerArt from "./assets/portfolio-growth-banner.png";
import oceanArt from "./assets/home-ocean-shell-scene.png";
import sproutArt from "./assets/sprout-tile.png";
import mountainArt from "./assets/mountain-tile.png";
import headingSpark from "./assets/heading-spark.png";

type Page = "home" | "portfolio";
type SortKey = "created_at" | "ticker" | "price";

const quoteLabels: Record<QuoteStatus, string> = {
  refreshed: "Updated quote",
  cached: "Cached quote",
  stale: "Stale quote",
  unavailable: "Price unavailable",
  unsupported_market: "Market unsupported",
};

function pageFromPath(): Page {
  return window.location.pathname.startsWith("/portfolios/") ? "portfolio" : "home";
}

function goTo(page: Page, portfolioId?: string) {
  window.history.pushState(null, "", page === "portfolio" && portfolioId ? `/portfolios/${encodeURIComponent(portfolioId)}/` : "/home/");
  window.dispatchEvent(new PopStateEvent("popstate"));
}

function portfolioIdFromPath(): string | null {
  const match = window.location.pathname.match(/^\/portfolios\/([^/]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

function BellIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" /></svg>;
}

function UserIcon() {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="12" cy="7" r="4" /><path d="M4 21v-2a8 8 0 0 1 16 0v2H4Z" /></svg>;
}

function Navbar({ page, portfolios, selectedId }: { page: Page; portfolios: Portfolio[]; selectedId: string | null }) {
  const portfolioMenu = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const closeOutside = (event: PointerEvent) => {
      if (portfolioMenu.current && !portfolioMenu.current.contains(event.target as Node)) portfolioMenu.current.open = false;
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, []);

  return (
    <header className="site-header">
      <nav className="nav-shell" aria-label="Main navigation">
        <button className="brand" type="button" onClick={() => goTo("home")} aria-label="Foliolo home">
          <img src={logo} alt="" /><span>Foliolo</span>
        </button>
        <div className="nav-links">
          <button className={page === "home" ? "nav-link active pixel-frame" : "nav-link"} type="button" aria-current={page === "home" ? "page" : undefined} onClick={() => goTo("home")}>Home</button>
          <details className="portfolio-nav" ref={portfolioMenu}>
            <summary className={page === "portfolio" ? "nav-link active pixel-frame" : "nav-link"}>Portfolios <span className="nav-chevron" aria-hidden="true">⌄</span></summary>
            <div className="portfolio-menu pixel-frame">
              {portfolios.map((portfolio) => <button key={portfolio.portfolio_id} type="button" aria-current={selectedId === portfolio.portfolio_id && page === "portfolio" ? "page" : undefined} onClick={() => { portfolioMenu.current!.open = false; goTo("portfolio", portfolio.portfolio_id); }}>{portfolio.name}</button>)}
              {portfolios.length === 0 && <small>No portfolios yet</small>}
            </div>
          </details>
        </div>
        <div className="nav-icons">
          <button className="icon-button" type="button" disabled aria-label="Notifications are coming later" title="Notifications are coming later"><BellIcon /></button>
          <button className="icon-button" type="button" disabled={!authEnabled} onClick={() => void signOut()} aria-label={authEnabled ? "Sign out" : "Profiles are coming later"} title={authEnabled ? "Sign out" : "Profiles are coming later"}><UserIcon /></button>
        </div>
      </nav>
    </header>
  );
}

function HomePage({ portfolios, holdings, selectedId, loading, error, hasLoaded, onRetry, value, role, onCreated }: { portfolios: Portfolio[]; holdings: Holding[]; selectedId: string | null; loading: boolean; error: string | null; hasLoaded: boolean; onRetry: () => void; value: ReturnType<typeof portfolioValue>; role: "owner" | "visitor"; onCreated: (portfolio: Portfolio) => void }) {
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState(false);
  return (
    <main className="home-page">
      <div className="home-content">
        <div className="home-heading">
          <h1>My Portfolios <img className="heading-spark" src={headingSpark} alt="" aria-hidden="true" /></h1>
          <div className="home-toolbar"><p>{loading ? "Loading portfolios…" : `${portfolios.length} ${portfolios.length === 1 ? "portfolio" : "portfolios"}`}</p><div className="home-toolbar-actions"><button className="toolbar-action pixel-frame" type="button" disabled={role === "visitor" && portfolios.length >= 2} onClick={() => setCreating(true)}>＋ New Portfolio</button>{!loading && portfolios.length > 0 && <button className="toolbar-action pixel-frame" type="button" onClick={() => setDeleting(true)}>▤ Delete portfolio</button>}</div></div>
        </div>
        {error && <div className="inline-alert" role="alert">{error} {!hasLoaded && <button className="retry-link" type="button" onClick={onRetry}>Try again</button>}</div>}
        <div className="portfolio-list" aria-busy={loading}>
          {loading ? <div className="portfolio-loading-frame pixel-frame"><LoadingMark /></div> : portfolios.map((portfolio) => <button key={portfolio.portfolio_id} className="portfolio-row pixel-frame" type="button" onClick={() => goTo("portfolio", portfolio.portfolio_id)}
              aria-label={`Open ${portfolio.name}`}>
              <img className="portfolio-icon" src={mountainArt} alt="" aria-hidden="true" />
              <span className="portfolio-row-name"><strong>{portfolio.name}</strong><small>{portfolio.portfolio_id === selectedId && hasLoaded ? `${holdings.length} ${holdings.length === 1 ? "holding" : "holdings"}` : "Open portfolio"}</small></span>
              {portfolio.portfolio_id === selectedId && value && <span className="portfolio-row-value">{formatMoney(value.total, value.currency)}</span>}
              <span className="row-chevron" aria-hidden="true">›</span>
            </button>)}
        </div>
        {!loading && !error && portfolios.length === 0 && <p className="quiet-state">You don’t have a portfolio yet. Create one to get started.</p>}
        {role === "visitor" && <p className="home-footnote">Visitor accounts can keep up to 2 portfolios with 20 tickers each.</p>}
      </div>
      <img className="home-ocean-art" src={oceanArt} alt="" aria-hidden="true" />
      {creating && <PortfolioDialog kind="create" onClose={() => setCreating(false)} onCreated={onCreated} />}
      {deleting && <PortfolioDialog kind="delete" portfolios={portfolios} onClose={() => setDeleting(false)} onDeleted={() => { setDeleting(false); window.location.reload(); }} />}
    </main>
  );
}

function TickerBadge({ ticker }: { ticker: string }) {
  const tone = ticker.charCodeAt(0) % 2 === 0 ? "gold" : "blue";
  return <span className={`ticker-badge ${tone} pixel-frame`}>{ticker}</span>;
}

function quoteTime(holding: Holding): string | null {
  if (!holding.market_quote) return null;
  return formatUpdatedAt(new Date(holding.market_quote.timestamp * 1000));
}

function HoldingsTable({ holdings, showValue, value, hasLoaded }: { holdings: Holding[]; showValue: boolean; value: ReturnType<typeof portfolioValue>; hasLoaded: boolean }) {
  const [sortKey, setSortKey] = useState<SortKey>("created_at");
  const [ascending, setAscending] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(5);
  const ordered = useMemo(() => [...holdings].sort((a, b) => {
    const comparison = sortKey === "created_at"
      ? Date.parse(a.created_at) - Date.parse(b.created_at)
      : sortKey === "ticker"
        ? a.ticker.localeCompare(b.ticker)
        : (a.market_quote ? Number(a.market_quote.price) : -1) - (b.market_quote ? Number(b.market_quote.price) : -1);
    return (ascending ? comparison : -comparison) || a.holding_id.localeCompare(b.holding_id);
  }), [holdings, sortKey, ascending]);
  const pages = Math.max(1, Math.ceil(holdings.length / pageSize));
  const currentPage = Math.min(page, pages);
  const visible = ordered.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  const from = holdings.length ? (currentPage - 1) * pageSize + 1 : 0;
  const to = Math.min(currentPage * pageSize, holdings.length);

  function changeSort(key: SortKey) {
    setAscending(sortKey === key ? !ascending : true);
    setSortKey(key);
    setPage(1);
  }

  return (
    <div className="table-side">
      <div className="holdings-table-frame pixel-frame">
        <div className="table-scroller">
          <table className="holdings-table">
            <thead><tr>
              <th scope="col"><button className="sort-button" type="button" onClick={() => changeSort("ticker")}>Ticker <span aria-hidden="true">{sortKey === "ticker" ? (ascending ? "↑" : "↓") : "↕"}</span></button></th>
              <th scope="col">Instrument</th>
              <th scope="col" className="numeric"><button className="sort-button" type="button" onClick={() => changeSort("price")}>Price <span aria-hidden="true">{sortKey === "price" ? (ascending ? "↑" : "↓") : "↕"}</span></button></th>
              <th scope="col" className="numeric">Price last updated</th>
              {showValue && <th scope="col" className="numeric">Value ({value?.currency})</th>}
              {showValue && <th scope="col" className="numeric">Weight</th>}
            </tr></thead>
            <tbody>
              {visible.map((holding) => {
                const holdingValue = holding.quantity && holding.market_quote
                  ? Number(holding.quantity) * Number(holding.market_quote.price)
                  : null;
                const weight = holdingValue !== null && value ? (holdingValue / value.total) * 100 : null;
                return <tr key={holding.holding_id}>
                  <td><TickerBadge ticker={holding.ticker} /></td>
                  <td><span className="instrument-name">{holding.instrument_type === "Common Stock" ? "Stock" : holding.instrument_type ?? "Type unavailable"}</span><small className="instrument-sub">{holding.exchange} · {holding.currency}{holding.account ? ` · ${holding.account}` : ""}</small></td>
                  <td className="numeric price-cell">
                    <strong>{holding.market_quote ? formatMoney(holding.market_quote.price, holding.market_quote.currency) : "—"}</strong>
                    <small>{quoteLabels[holding.quote_status]}</small>
                  </td>
                  <td className="numeric quote-time">{quoteTime(holding) ?? "—"}</td>
                  {showValue && <td className="numeric">{holdingValue === null ? "—" : formatMoney(holdingValue, value!.currency)}</td>}
                  {showValue && <td className="numeric">{weight === null ? "—" : `${weight.toFixed(1)}%`}</td>}
                </tr>;
              })}
              {holdings.length === 0 && <tr><td className="empty-table" colSpan={showValue ? 6 : 4}>{hasLoaded ? "No holdings are saved in this portfolio yet." : "Holdings have not loaded yet."}</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
      <div className="pagination">
        <span>Showing {from}–{to} of {holdings.length}</span>
        <div className="page-controls" aria-label="Table pagination">
          <button className="pixel-frame" type="button" aria-label="Previous page" disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)}>‹</button>
          <span className="current-page pixel-frame" aria-current="page">{currentPage}</span>
          <span className="page-total">of {pages}</span>
          <button className="pixel-frame" type="button" aria-label="Next page" disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)}>›</button>
        </div>
        <label className="page-size">Rows <span className="pixel-select pixel-frame"><select value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1); }}><option value={5}>5</option><option value={10}>10</option><option value={20}>20</option><option value={50}>50</option></select></span></label>
      </div>
    </div>
  );
}

function PortfolioPage({ portfolio, holdings, loading, error, updatedAt, onRefresh, onRenamed, value }: { portfolio: Portfolio | null; holdings: Holding[]; loading: boolean; error: string | null; updatedAt: Date | null; onRefresh: () => Promise<void>; onRenamed: (id: string, name: string) => void; value: ReturnType<typeof portfolioValue> }) {
  const [showValue, setShowValue] = useState(false);
  const [dialogKind, setDialogKind] = useState<"add" | "delete" | null>(null);
  const [portfolioDialog, setPortfolioDialog] = useState<"rename" | "delete" | null>(null);
  const detailsVisible = showValue && value !== null;
  return (
    <main className="portfolio-page">
      <section className="portfolio-hero" aria-labelledby="portfolio-title">
        <div className="hero-copy">
          <div className="portfolio-title-row"><img className="hero-icon" src={sproutArt} alt="" aria-hidden="true" /><div><h1 id="portfolio-title">{portfolio?.name ?? "Portfolio"}</h1><p>{updatedAt ? `${holdings.length} ${holdings.length === 1 ? "holding" : "holdings"}` : loading ? "Loading holdings…" : "Holdings unavailable"}</p></div></div>
          {portfolio && <div className="portfolio-actions"><button type="button" className="toolbar-action pixel-frame" onClick={() => setPortfolioDialog("rename")}>Rename portfolio</button><button type="button" className="toolbar-action pixel-frame" onClick={() => setPortfolioDialog("delete")}>Delete portfolio</button></div>}
          {value && <div className="portfolio-total"><strong>{formatMoney(value.total, value.currency)}</strong><small>Estimated current value · {value.currency}</small></div>}
        </div>
        <div className="banner-art-wrap"><img src={bannerArt} alt="" aria-hidden="true" /></div>
      </section>

      <section className="holdings-section" aria-labelledby="holdings-heading">
        {!value && holdings.length > 0 && <p className="availability-note">Value and weight need quantities and current quotes for every holding in one currency.</p>}
        {error && <div className="inline-alert" role="alert">{error} Existing prices are still shown.</div>}
        <div className="holdings-toolbar">
          <h2 id="holdings-heading" className="section-tab">Holdings</h2>
          <span className="updated-label">{updatedAt ? `Updated: ${formatUpdatedAt(updatedAt)}` : "Not refreshed yet"}</span>
          <div className="toolbar-spacer" />
          <button className="refresh-button pixel-frame" type="button" onClick={onRefresh} disabled={loading} aria-label="Refresh all holdings and market quotes">{loading ? "Refreshing…" : "↻ Refresh"}</button>
          <span className="toolbar-divider" aria-hidden="true" />
          <label className="toggle-label" title={value ? "Show estimated values and holding allocation" : "Requires quantity and a current quote for every holding in one currency"}>
            <span>Show value &amp; weight</span>
            <input type="checkbox" checked={detailsVisible} disabled={!value} onChange={(event) => setShowValue(event.target.checked)} />
            <span className="toggle-track" aria-hidden="true"><span /></span>
          </label>
          <button className="toolbar-action pixel-frame" type="button" onClick={() => setDialogKind("add")}>＋ Add ticker</button>
          <button className="toolbar-action pixel-frame" type="button" onClick={() => setDialogKind("delete")} disabled={holdings.length === 0}>▤ Delete ticker</button>
        </div>
        <div className={loading ? "holdings-content loading" : detailsVisible ? "holdings-content with-allocation" : "holdings-content"} aria-busy={loading}>
          {loading ? <div className="holdings-table-frame pixel-frame loading-table-frame"><LoadingMark /></div> : <>
            <HoldingsTable holdings={holdings} showValue={detailsVisible} value={value} hasLoaded={updatedAt !== null} />
            {detailsVisible && <AllocationChart allocations={value.allocations} holdingCount={holdings.length} />}
          </>}
        </div>
      </section>
      {dialogKind && portfolio && <HoldingDialog kind={dialogKind} holdings={holdings} portfolioId={portfolio.portfolio_id} onClose={() => setDialogKind(null)} onChanged={onRefresh} />}
      {portfolioDialog && portfolio && <PortfolioDialog kind={portfolioDialog} portfolio={portfolio} onClose={() => setPortfolioDialog(null)} onRenamed={onRenamed} onDeleted={() => { setPortfolioDialog(null); goTo("home"); window.location.reload(); }} />}
    </main>
  );
}

export default function App({ role }: { role: "owner" | "visitor" }) {
  const [page, setPage] = useState<Page>(pageFromPath);
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(portfolioIdFromPath);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [loadedPortfolioId, setLoadedPortfolioId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const requestVersion = useRef(0);

  useEffect(() => {
    if (window.location.hash.startsWith("#/")) {
      const legacyPage = window.location.hash.startsWith("#/portfolios/default") ? "portfolio" : "home";
      window.history.replaceState(null, "", legacyPage === "portfolio" ? "/portfolios/default/" : "/home/");
    } else if (window.location.pathname === "/") {
      window.history.replaceState(null, "", "/home/");
    }
    const onLocationChange = () => { setPage(pageFromPath()); setSelectedId(portfolioIdFromPath()); };
    onLocationChange();
    window.addEventListener("popstate", onLocationChange);
    return () => window.removeEventListener("popstate", onLocationChange);
  }, []);

  const refresh = useCallback(async () => {
    if (import.meta.env.DEV && new URLSearchParams(window.location.search).get("preview") === "loading") return;
    const version = ++requestVersion.current;
    setLoading(true);
    setError(null);
    try {
      let selected = selectedId;
      if (!selected || portfolios.length === 0) {
        const available = await listPortfolios();
        if (version !== requestVersion.current) return;
        setPortfolios(available);
        selected = available.find((item) => item.portfolio_id === selected)?.portfolio_id ?? available[0]?.portfolio_id ?? null;
        if (page === "portfolio" && selected && selectedId !== selected) goTo("portfolio", selected);
      }
      if (!selected) {
        setHoldings([]);
        setLoadedPortfolioId(null);
        setUpdatedAt(null);
        if (page === "portfolio") goTo("home");
        return;
      }
      const result = await listHoldings(selected);
      if (version !== requestVersion.current) return;
      setHoldings(result);
      setLoadedPortfolioId(selected);
      setUpdatedAt(new Date());
    } catch (reason) {
      if (version === requestVersion.current) setError(reason instanceof Error ? reason.message : "The portfolio could not be loaded.");
    } finally {
      if (version === requestVersion.current) setLoading(false);
    }
  }, [page, portfolios.length, selectedId]);

  useEffect(() => { void refresh(); }, [refresh]);
  const value = useMemo(() => portfolioValue(holdings), [holdings]);

  return <>
    <Navbar page={page} portfolios={portfolios} selectedId={selectedId} />
    {page === "home"
      ? <HomePage portfolios={portfolios} holdings={holdings} selectedId={loadedPortfolioId} loading={loading} error={error} hasLoaded={updatedAt !== null} onRetry={() => void refresh()} value={value} role={role} onCreated={(portfolio) => { setPortfolios((current) => [...current, portfolio]); goTo("portfolio", portfolio.portfolio_id); }} />
      : <PortfolioPage portfolio={portfolios.find((item) => item.portfolio_id === selectedId) ?? null} holdings={holdings} loading={loading} error={error} updatedAt={updatedAt} onRefresh={refresh} onRenamed={(id, name) => setPortfolios((current) => current.map((item) => item.portfolio_id === id ? { ...item, name } : item))} value={value} />}
  </>;
}

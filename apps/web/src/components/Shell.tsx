import {
  Activity,
  BarChart3,
  BetweenHorizontalStart,
  ChartNoAxesCombined,
  Database,
  Gauge,
  Layers3,
  Menu,
  Printer,
  RefreshCcw,
  Scale,
  Plus,
  X,
} from "lucide-react";
import { useEffect, useRef, type PropsWithChildren } from "react";
import type { AnalysisViewMode, PageKey, PortfolioRecord } from "../types";
import { shortDate } from "../lib/format";

const NAVIGATION: { key: PageKey; label: string; icon: typeof Gauge }[] = [
  { key: "home", label: "Dashboard", icon: Gauge },
  { key: "risk", label: "Portfolio", icon: Activity },
  { key: "exposures", label: "Factors", icon: Layers3 },
  { key: "performance", label: "Strategy Tear Sheet", icon: BarChart3 },
  { key: "passive-comparison", label: "Passive", icon: BetweenHorizontalStart },
  { key: "transition", label: "Rebalance", icon: Scale },
  { key: "data", label: "Data", icon: Database },
];

interface ShellProps extends PropsWithChildren {
  page: PageKey;
  onPageChange: (page: PageKey) => void;
  pageHref: (page: PageKey) => string;
  portfolios: PortfolioRecord[];
  selectedId: string;
  onPortfolioChange: (id: string) => void;
  viewMode: AnalysisViewMode;
  onViewModeChange: (mode: AnalysisViewMode) => void;
  onUpload: () => void;
  onRefresh: () => void;
  mobileOpen: boolean;
  onMobileOpen: (open: boolean) => void;
}

function PrimaryNavigation({
  page,
  onPageChange,
  pageHref,
}: {
  page: PageKey;
  onPageChange: (page: PageKey) => void;
  pageHref: (page: PageKey) => string;
}) {
  return (
    <nav className="primary-navigation" aria-label="Primary navigation">
      {NAVIGATION.map((item) => {
        const Icon = item.icon;
        return (
          <a
            key={item.key}
            href={pageHref(item.key)}
            className={page === item.key ? "nav-item nav-item--active" : "nav-item"}
            aria-current={page === item.key ? "page" : undefined}
            onClick={(event) => {
              if (
                event.button !== 0
                || event.metaKey
                || event.ctrlKey
                || event.shiftKey
                || event.altKey
              ) return;
              event.preventDefault();
              onPageChange(item.key);
              window.scrollTo({ top: 0, behavior: "auto" });
            }}
          >
            <Icon size={19} strokeWidth={1.8} />
            {item.label}
          </a>
        );
      })}
    </nav>
  );
}

export function Shell({
  page,
  onPageChange,
  pageHref,
  portfolios,
  selectedId,
  onPortfolioChange,
  viewMode,
  onViewModeChange,
  onUpload,
  onRefresh,
  mobileOpen,
  onMobileOpen,
  children,
}: ShellProps) {
  const selected = portfolios.find((portfolio) => portfolio.id === selectedId);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!mobileOpen) return;
    const priorOverflow = document.body.style.overflow;
    const menuButton = menuButtonRef.current;
    document.body.style.overflow = "hidden";
    const focusFrame = window.requestAnimationFrame(() => closeButtonRef.current?.focus());

    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") onMobileOpen(false);
    }
    function containFocus(event: KeyboardEvent) {
      if (event.key !== "Tab") return;
      const drawer = closeButtonRef.current?.closest<HTMLElement>("[role='dialog']");
      if (!drawer) return;
      const focusable = [...drawer.querySelectorAll<HTMLElement>(
        "button:not([disabled]), select:not([disabled]), a[href], [tabindex]:not([tabindex='-1'])",
      )];
      const first = focusable[0];
      const last = focusable.at(-1);
      if (!first || !last) return;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    window.addEventListener("keydown", closeOnEscape);
    window.addEventListener("keydown", containFocus);
    return () => {
      window.cancelAnimationFrame(focusFrame);
      window.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("keydown", containFocus);
      document.body.style.overflow = priorOverflow;
      menuButton?.focus();
    };
  }, [mobileOpen, onMobileOpen]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <button
          ref={menuButtonRef}
          className="icon-button mobile-only"
          onClick={() => onMobileOpen(true)}
          aria-label="Open menu"
          aria-expanded={mobileOpen}
          aria-controls="mobile-navigation"
        >
          <Menu size={21} />
        </button>
        <div className="topbar-brand">
          <div className="brand-mark" aria-hidden="true"><ChartNoAxesCombined size={23} strokeWidth={2.3} /></div>
          <div>
            <strong>Portfolio Analyst</strong>
            <span>Active vs passive</span>
          </div>
        </div>
        <div className="desktop-navigation">
          <PrimaryNavigation page={page} onPageChange={onPageChange} pageHref={pageHref} />
        </div>
        <div className="portfolio-picker">
          <label htmlFor="portfolio-select">Portfolio</label>
          <select
            id="portfolio-select"
            value={selectedId}
            onChange={(event) => onPortfolioChange(event.target.value)}
          >
            {portfolios.map((portfolio) => (
              <option value={portfolio.id} key={portfolio.id}>
                {portfolio.name}
              </option>
            ))}
          </select>
          {selected && <span>As of {shortDate(selected.snapshot_date)}</span>}
        </div>
        <div className="view-mode-picker desktop-view-mode">
          <label htmlFor="analysis-view-mode">Detail</label>
          <select
            id="analysis-view-mode"
            value={viewMode}
            onChange={(event) => onViewModeChange(event.target.value as AnalysisViewMode)}
          >
            <option value="basic">Basic</option>
            <option value="advanced">Advanced</option>
          </select>
        </div>
        <div className="topbar-actions">
          <button className="icon-button" onClick={onRefresh} aria-label="Refresh analysis">
            <RefreshCcw size={19} />
          </button>
          <button className="secondary-button print-action" onClick={() => window.print()}>
            <Printer size={18} />
            Print
          </button>
          <button className="primary-button setup-action" onClick={onUpload} aria-label={selected && !selected.is_demo ? "Update data" : "Set up account"}>
            <Plus size={18} />
            <span>{selected && !selected.is_demo ? "Update data" : "Set up account"}</span>
          </button>
        </div>
      </header>

      {mobileOpen && (
        <>
          <button className="mobile-menu-scrim" onClick={() => onMobileOpen(false)} aria-label="Close menu" tabIndex={-1} />
          <aside className="sidebar sidebar--open" id="mobile-navigation" role="dialog" aria-modal="true" aria-label="Mobile navigation">
            <div className="brand-row">
              <div className="brand-mark" aria-hidden="true"><ChartNoAxesCombined size={23} strokeWidth={2.3} /></div>
              <div>
                <strong>Portfolio Analyst</strong>
                <span>Active vs passive</span>
              </div>
              <button ref={closeButtonRef} className="icon-button" onClick={() => onMobileOpen(false)} aria-label="Close menu">
                <X size={20} />
              </button>
            </div>
            <PrimaryNavigation
              page={page}
              pageHref={pageHref}
              onPageChange={(nextPage) => {
                onPageChange(nextPage);
                onMobileOpen(false);
              }}
            />
            <div className="sidebar-view-mode">
              <label htmlFor="analysis-view-mode-mobile">Analysis detail</label>
              <select
                id="analysis-view-mode-mobile"
                value={viewMode}
                onChange={(event) => onViewModeChange(event.target.value as AnalysisViewMode)}
              >
                <option value="basic">Basic</option>
                <option value="advanced">Advanced</option>
              </select>
              <p>Basic keeps the decision-critical report. Advanced adds the full diagnostic workspace.</p>
            </div>
            <div className="sidebar-note">
              <span className="status-dot" />
              Local-first
              <p>Uploads are parsed in memory. Brokerage credentials are never requested.</p>
            </div>
          </aside>
        </>
      )}

      <div className="workspace">
        <main className="main-content">{children}</main>
      </div>
    </div>
  );
}

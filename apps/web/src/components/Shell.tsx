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
import type { PageKey, PortfolioRecord } from "../types";
import { PortfolioPicker } from "./PortfolioPicker";

const NAVIGATION: { key: PageKey; label: string; icon: typeof Gauge }[] = [
  { key: "home", label: "Dashboard", icon: Gauge },
  { key: "performance", label: "Performance", icon: BarChart3 },
  { key: "risk", label: "Risk", icon: Activity },
  { key: "exposures", label: "Factors", icon: Layers3 },
  { key: "passive-comparison", label: "Passive alternative", icon: BetweenHorizontalStart },
  { key: "transition", label: "Rebalance", icon: Scale },
  { key: "data", label: "Data & assumptions", icon: Database },
];

interface ShellProps extends PropsWithChildren {
  page: PageKey;
  onPageChange: (page: PageKey) => void;
  pageHref: (page: PageKey) => string;
  portfolios: PortfolioRecord[];
  selectedId: string;
  onPortfolioChange: (id: string) => void;
  onUpload: () => void;
  onRefresh: () => void;
  refreshBusy?: boolean;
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
  onUpload,
  onRefresh,
  refreshBusy = false,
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
        <PortfolioPicker
          portfolios={portfolios}
          selectedId={selectedId}
          onChange={onPortfolioChange}
        />
        <div className="topbar-actions">
          <button
            className={refreshBusy ? "icon-button is-busy" : "icon-button"}
            onClick={onRefresh}
            aria-label={refreshBusy ? "Refreshing analysis" : "Refresh analysis"}
            aria-busy={refreshBusy}
            disabled={refreshBusy}
          >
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
        <footer className="application-footer">
          <span>Portfolio Analyst is open source under AGPL-3.0-only.</span>
          <a href="https://github.com/bgits/personal_portfolio_analyst" target="_blank" rel="noreferrer">Source</a>
          <a href="https://github.com/bgits/personal_portfolio_analyst/blob/main/LICENSE" target="_blank" rel="noreferrer">License</a>
          <a href="https://github.com/bgits/personal_portfolio_analyst/blob/main/NOTICE.md" target="_blank" rel="noreferrer">Data notices</a>
        </footer>
      </div>
    </div>
  );
}

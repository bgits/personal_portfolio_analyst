import {
  Activity,
  BarChart3,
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
import type { PropsWithChildren } from "react";
import type { PageKey, PortfolioRecord } from "../types";
import { shortDate } from "../lib/format";

const NAVIGATION: { key: PageKey; label: string; icon: typeof Gauge }[] = [
  { key: "overview", label: "Overview", icon: Gauge },
  { key: "risk", label: "Risk", icon: Activity },
  { key: "factors", label: "Factors", icon: Layers3 },
  { key: "rebalance", label: "Rebalance Lab", icon: Scale },
  { key: "performance", label: "Performance", icon: BarChart3 },
  { key: "data", label: "Data & Methodology", icon: Database },
];

interface ShellProps extends PropsWithChildren {
  page: PageKey;
  onPageChange: (page: PageKey) => void;
  portfolios: PortfolioRecord[];
  selectedId: string;
  onPortfolioChange: (id: string) => void;
  onUpload: () => void;
  onRefresh: () => void;
  mobileOpen: boolean;
  onMobileOpen: (open: boolean) => void;
}

export function Shell({
  page,
  onPageChange,
  portfolios,
  selectedId,
  onPortfolioChange,
  onUpload,
  onRefresh,
  mobileOpen,
  onMobileOpen,
  children,
}: ShellProps) {
  const selected = portfolios.find((portfolio) => portfolio.id === selectedId);
  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileOpen ? "sidebar--open" : ""}`}>
        <div className="brand-row">
          <div className="brand-mark" aria-hidden="true">
            PA
          </div>
          <div>
            <strong>Portfolio Analyst</strong>
            <span>Private workspace</span>
          </div>
          <button className="icon-button mobile-only" onClick={() => onMobileOpen(false)} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>
        <nav aria-label="Primary navigation">
          {NAVIGATION.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                className={page === item.key ? "nav-item nav-item--active" : "nav-item"}
                aria-current={page === item.key ? "page" : undefined}
                onClick={() => {
                  onPageChange(item.key);
                  onMobileOpen(false);
                  window.scrollTo({ top: 0, behavior: "auto" });
                }}
              >
                <Icon size={18} strokeWidth={1.7} />
                {item.label}
              </button>
            );
          })}
        </nav>
        <div className="sidebar-note">
          <span className="status-dot" />
          Local-first
          <p>Uploads are parsed in memory. Brokerage credentials are never requested.</p>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <button className="icon-button mobile-only" onClick={() => onMobileOpen(true)} aria-label="Open menu">
            <Menu size={20} />
          </button>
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
          <div className="topbar-actions">
            <button className="icon-button" onClick={onRefresh} aria-label="Refresh analysis">
              <RefreshCcw size={18} />
            </button>
            <button className="secondary-button print-action" onClick={() => window.print()}>
              <Printer size={17} />
              Print report
            </button>
            <button className="primary-button" onClick={onUpload}>
              <Plus size={17} />
              Set up account
            </button>
          </div>
        </header>
        <main className="main-content">{children}</main>
      </div>
    </div>
  );
}

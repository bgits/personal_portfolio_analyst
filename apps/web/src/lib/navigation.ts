import type { PageKey, PerformanceRange } from "../types";

export const PAGE_KEYS: readonly PageKey[] = [
  "home",
  "performance",
  "risk",
  "exposures",
  "passive-comparison",
  "transition",
  "data",
];

export const PERFORMANCE_RANGES: readonly PerformanceRange[] = ["all", "1y", "3y", "5y"];
export const DATA_SECTIONS = ["capabilities", "sources", "exclusions", "methodology"] as const;

export type DataSection = (typeof DATA_SECTIONS)[number];

export interface AppRoute {
  portfolioId: string;
  page: PageKey;
  performanceRange?: PerformanceRange;
  riskHolding?: string;
  dataSection?: DataSection;
}

function isPageKey(value: string): value is PageKey {
  return PAGE_KEYS.includes(value as PageKey);
}

function isPerformanceRange(value: string): value is PerformanceRange {
  return PERFORMANCE_RANGES.includes(value as PerformanceRange);
}

function isDataSection(value: string): value is DataSection {
  return DATA_SECTIONS.includes(value as DataSection);
}

export function parseAppRoute(pathname: string, search = ""): AppRoute | null {
  const match = pathname.match(/^\/portfolios\/([^/]+)\/([^/]+)\/?$/);
  if (!match || !isPageKey(match[2])) return null;

  let portfolioId: string;
  try {
    portfolioId = decodeURIComponent(match[1]);
  } catch {
    return null;
  }
  if (!portfolioId) return null;

  const page = match[2];
  const params = new URLSearchParams(search);
  const route: AppRoute = { portfolioId, page };
  if (page === "performance") {
    const range = params.get("range");
    if (range && isPerformanceRange(range)) route.performanceRange = range;
  } else if (page === "risk") {
    const holding = params.get("holding")?.trim().toUpperCase();
    if (holding && /^[A-Z0-9.\-^]{1,20}$/.test(holding)) route.riskHolding = holding;
  } else if (page === "data") {
    const section = params.get("section");
    if (section && isDataSection(section)) route.dataSection = section;
  }
  return route;
}

export function buildAppPath(route: AppRoute): string {
  const path = `/portfolios/${encodeURIComponent(route.portfolioId)}/${route.page}`;
  const params = new URLSearchParams();
  if (route.page === "performance" && route.performanceRange && route.performanceRange !== "all") {
    params.set("range", route.performanceRange);
  }
  if (route.page === "risk" && route.riskHolding) {
    params.set("holding", route.riskHolding.trim().toUpperCase());
  }
  if (route.page === "data" && route.dataSection) params.set("section", route.dataSection);
  const query = params.toString();
  return query ? `${path}?${query}` : path;
}

export function routeForPage(
  portfolioId: string,
  page: PageKey,
  performanceRange: PerformanceRange = "all",
): AppRoute {
  return page === "performance"
    ? { portfolioId, page, performanceRange }
    : { portfolioId, page };
}

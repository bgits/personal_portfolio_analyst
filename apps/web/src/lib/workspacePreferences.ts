import type {
  AnalysisViewMode,
  FactorBand,
  FactorKey,
  FactorPolicy,
  PageKey,
  PerformanceRange,
} from "../types";
import { PAGE_KEYS, PERFORMANCE_RANGES } from "./navigation";

const STORAGE_KEY = "portfolio-analyst.workspace.v1";
const STORAGE_VERSION = 1;
const MAX_SAVED_TRANSITIONS = 20;

export const HOLDING_COLUMN_KEYS = [
  "type",
  "market-value",
  "capital",
  "modeled-risk",
] as const;

export type HoldingColumnKey = (typeof HOLDING_COLUMN_KEYS)[number];

export interface SavedTransitionDraft {
  id: string;
  name: string;
  createdAt: string;
  snapshotDate: string;
  factorModelId: string;
  policy: FactorPolicy;
}

interface PortfolioPreferences {
  performanceRange: PerformanceRange;
  holdingColumns: HoldingColumnKey[];
  performanceMetricKeys: string[];
  savedTransitions: SavedTransitionDraft[];
}

interface WorkspacePreferences {
  version: 1;
  lastPortfolioId: string | null;
  lastPage: PageKey;
  viewMode: AnalysisViewMode;
  portfolios: Record<string, PortfolioPreferences>;
}

const DEFAULT_HOLDING_COLUMNS: HoldingColumnKey[] = [...HOLDING_COLUMN_KEYS];
const FACTOR_KEYS: FactorKey[] = [
  "beta",
  "size",
  "momentum",
  "residual_volatility",
  "liquidity",
  "value",
  "growth",
  "quality",
  "leverage",
  "dividend_yield",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function uniqueStrings(value: unknown, max = 100): string[] {
  if (!Array.isArray(value)) return [];
  return [...new Set(value.filter((item): item is string => (
    typeof item === "string" && item.length > 0 && item.length <= 100
  )))].slice(0, max);
}

function isPageKey(value: unknown): value is PageKey {
  return typeof value === "string" && PAGE_KEYS.includes(value as PageKey);
}

function isPerformanceRange(value: unknown): value is PerformanceRange {
  return typeof value === "string" && PERFORMANCE_RANGES.includes(value as PerformanceRange);
}

function normalizeFactorBand(value: unknown): FactorBand | null {
  if (!isRecord(value)) return null;
  if (
    typeof value.key !== "string"
    || !FACTOR_KEYS.includes(value.key as FactorKey)
    || typeof value.label !== "string"
    || typeof value.direction !== "string"
    || typeof value.lower_bound !== "number"
    || !Number.isFinite(value.lower_bound)
    || typeof value.upper_bound !== "number"
    || !Number.isFinite(value.upper_bound)
  ) return null;
  return {
    key: value.key as FactorKey,
    label: value.label.slice(0, 100),
    direction: value.direction.slice(0, 200),
    lower_bound: value.lower_bound,
    upper_bound: value.upper_bound,
  };
}

function normalizeFactorPolicy(value: unknown): FactorPolicy | null {
  if (!isRecord(value)) return null;
  const numericKeys = [
    "max_position_weight",
    "max_sector_weight",
    "max_theme_weight",
    "min_completion_weight",
    "max_completion_sleeve_weight",
    "turnover_limit",
  ] as const;
  if (numericKeys.some((key) => typeof value[key] !== "number" || !Number.isFinite(value[key]))) {
    return null;
  }
  if (
    typeof value.label !== "string"
    || typeof value.sector_constraint_enabled !== "boolean"
    || typeof value.theme_constraint_enabled !== "boolean"
    || !Array.isArray(value.factor_bands)
  ) return null;
  const factorBands = value.factor_bands.map(normalizeFactorBand);
  if (factorBands.some((band) => band === null)) return null;
  const enabledFactorKeys = uniqueStrings(value.enabled_factor_keys, FACTOR_KEYS.length)
    .filter((key): key is FactorKey => FACTOR_KEYS.includes(key as FactorKey));
  return {
    label: value.label.slice(0, 100),
    max_position_weight: value.max_position_weight as number,
    max_sector_weight: value.max_sector_weight as number,
    max_theme_weight: value.max_theme_weight as number,
    min_completion_weight: value.min_completion_weight as number,
    max_completion_sleeve_weight: value.max_completion_sleeve_weight as number,
    turnover_limit: value.turnover_limit as number,
    enabled_factor_keys: enabledFactorKeys,
    completion_destination_symbols: uniqueStrings(value.completion_destination_symbols, 250),
    sector_constraint_enabled: value.sector_constraint_enabled,
    theme_constraint_enabled: value.theme_constraint_enabled,
    factor_bands: factorBands as FactorBand[],
  };
}

function normalizeSavedTransition(value: unknown): SavedTransitionDraft | null {
  if (!isRecord(value)) return null;
  const policy = normalizeFactorPolicy(value.policy);
  if (
    !policy
    || typeof value.id !== "string"
    || !/^[a-zA-Z0-9-]{1,100}$/.test(value.id)
    || typeof value.name !== "string"
    || !value.name.trim()
    || typeof value.createdAt !== "string"
    || typeof value.snapshotDate !== "string"
    || typeof value.factorModelId !== "string"
  ) return null;
  return {
    id: value.id,
    name: value.name.trim().slice(0, 60),
    createdAt: value.createdAt,
    snapshotDate: value.snapshotDate.slice(0, 20),
    factorModelId: value.factorModelId.slice(0, 100),
    policy,
  };
}

function defaultPortfolioPreferences(): PortfolioPreferences {
  return {
    performanceRange: "all",
    holdingColumns: [...DEFAULT_HOLDING_COLUMNS],
    performanceMetricKeys: [],
    savedTransitions: [],
  };
}

function normalizePortfolioPreferences(value: unknown): PortfolioPreferences {
  if (!isRecord(value)) return defaultPortfolioPreferences();
  const holdingColumns = uniqueStrings(value.holdingColumns, HOLDING_COLUMN_KEYS.length)
    .filter((key): key is HoldingColumnKey => HOLDING_COLUMN_KEYS.includes(key as HoldingColumnKey));
  const savedTransitions = Array.isArray(value.savedTransitions)
    ? value.savedTransitions.map(normalizeSavedTransition).filter(
      (item): item is SavedTransitionDraft => item !== null,
    ).slice(0, MAX_SAVED_TRANSITIONS)
    : [];
  return {
    performanceRange: isPerformanceRange(value.performanceRange)
      ? value.performanceRange
      : "all",
    holdingColumns: Array.isArray(value.holdingColumns)
      ? holdingColumns
      : [...DEFAULT_HOLDING_COLUMNS],
    performanceMetricKeys: uniqueStrings(value.performanceMetricKeys),
    savedTransitions,
  };
}

function emptyWorkspacePreferences(): WorkspacePreferences {
  return {
    version: STORAGE_VERSION,
    lastPortfolioId: null,
    lastPage: "home",
    viewMode: "advanced",
    portfolios: {},
  };
}

function readWorkspacePreferences(): WorkspacePreferences {
  if (typeof window === "undefined") return emptyWorkspacePreferences();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return emptyWorkspacePreferences();
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.version !== STORAGE_VERSION) return emptyWorkspacePreferences();
    const portfolios: Record<string, PortfolioPreferences> = {};
    if (isRecord(parsed.portfolios)) {
      Object.entries(parsed.portfolios).slice(0, 100).forEach(([portfolioId, value]) => {
        if (portfolioId && portfolioId.length <= 100) {
          portfolios[portfolioId] = normalizePortfolioPreferences(value);
        }
      });
    }
    return {
      version: STORAGE_VERSION,
      lastPortfolioId: typeof parsed.lastPortfolioId === "string"
        ? parsed.lastPortfolioId.slice(0, 100)
        : null,
      lastPage: isPageKey(parsed.lastPage) ? parsed.lastPage : "home",
      viewMode: parsed.viewMode === "basic" ? "basic" : "advanced",
      portfolios,
    };
  } catch {
    return emptyWorkspacePreferences();
  }
}

function writeWorkspacePreferences(preferences: WorkspacePreferences): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
  } catch {
    // The app remains usable when storage is disabled or full.
  }
}

function updateWorkspacePreferences(
  update: (current: WorkspacePreferences) => WorkspacePreferences,
): void {
  writeWorkspacePreferences(update(readWorkspacePreferences()));
}

function updatePortfolioPreferences(
  portfolioId: string,
  update: (current: PortfolioPreferences) => PortfolioPreferences,
): void {
  updateWorkspacePreferences((current) => ({
    ...current,
    portfolios: {
      ...current.portfolios,
      [portfolioId]: update(current.portfolios[portfolioId] ?? defaultPortfolioPreferences()),
    },
  }));
}

export function getLastWorkspaceRoute(): { portfolioId: string | null; page: PageKey } {
  const current = readWorkspacePreferences();
  return { portfolioId: current.lastPortfolioId, page: current.lastPage };
}

export function rememberWorkspaceRoute(portfolioId: string, page: PageKey): void {
  updateWorkspacePreferences((current) => ({
    ...current,
    lastPortfolioId: portfolioId,
    lastPage: page,
  }));
}

export function getAnalysisViewMode(): AnalysisViewMode {
  return readWorkspacePreferences().viewMode;
}

export function setAnalysisViewMode(viewMode: AnalysisViewMode): void {
  updateWorkspacePreferences((current) => ({ ...current, viewMode }));
}

export function getPerformanceRange(portfolioId: string): PerformanceRange {
  return (readWorkspacePreferences().portfolios[portfolioId] ?? defaultPortfolioPreferences())
    .performanceRange;
}

export function setPerformanceRange(portfolioId: string, range: PerformanceRange): void {
  updatePortfolioPreferences(portfolioId, (current) => ({ ...current, performanceRange: range }));
}

export function getHoldingColumns(portfolioId: string): HoldingColumnKey[] {
  return [...(readWorkspacePreferences().portfolios[portfolioId] ?? defaultPortfolioPreferences())
    .holdingColumns];
}

export function setHoldingColumns(portfolioId: string, columns: HoldingColumnKey[]): void {
  const normalized = [...new Set(columns)].filter((key) => HOLDING_COLUMN_KEYS.includes(key));
  updatePortfolioPreferences(portfolioId, (current) => ({
    ...current,
    holdingColumns: normalized,
  }));
}

export function getPerformanceMetricKeys(portfolioId: string): string[] {
  return [...(readWorkspacePreferences().portfolios[portfolioId] ?? defaultPortfolioPreferences())
    .performanceMetricKeys];
}

export function setPerformanceMetricKeys(portfolioId: string, keys: string[]): void {
  updatePortfolioPreferences(portfolioId, (current) => ({
    ...current,
    performanceMetricKeys: uniqueStrings(keys),
  }));
}

export function getSavedTransitionDrafts(portfolioId: string): SavedTransitionDraft[] {
  return [...(readWorkspacePreferences().portfolios[portfolioId] ?? defaultPortfolioPreferences())
    .savedTransitions];
}

export function saveTransitionDraft(
  portfolioId: string,
  draft: SavedTransitionDraft,
): SavedTransitionDraft[] {
  let saved: SavedTransitionDraft[] = [];
  updatePortfolioPreferences(portfolioId, (current) => {
    saved = [draft, ...current.savedTransitions.filter((item) => item.id !== draft.id)]
      .slice(0, MAX_SAVED_TRANSITIONS);
    return { ...current, savedTransitions: saved };
  });
  return saved;
}

export function deleteTransitionDraft(portfolioId: string, draftId: string): SavedTransitionDraft[] {
  let saved: SavedTransitionDraft[] = [];
  updatePortfolioPreferences(portfolioId, (current) => {
    saved = current.savedTransitions.filter((item) => item.id !== draftId);
    return { ...current, savedTransitions: saved };
  });
  return saved;
}

export const workspaceStorageKeyForTests = STORAGE_KEY;

import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Activity, BarChart3, GripVertical, Plus, Search, ShieldCheck, TrendingDown, TrendingUp, X } from "lucide-react";
import { formatTearSheetValue, shortDate } from "../../lib/format";
import { hideMarketDataVendor } from "../../lib/presentationCopy";
import {
  isCoreDecisionMetric,
  orderTearSheetMetrics,
  tearSheetStatusLabel,
} from "../../lib/tearSheet";
import type { PassiveReplicaAnalysis, TearSheetMetric } from "../../types";
import { dropDestinationIndex, pointerPlacement } from "./metricReordering";

const KEY_STAT_PRESENTATION: Record<string, { label: string; detail: string }> = {
  active_return: {
    label: "Return edge vs benchmark",
    detail: "Full-period geometric return above or below the passive proxy.",
  },
  alpha: {
    label: "Alpha (annualized)",
    detail: "Return above what the strategy's benchmark sensitivity explains.",
  },
  sharpe: {
    label: "Sharpe ratio",
    detail: "Return earned per unit of volatility under the disclosed assumption.",
  },
  max_drawdown: {
    label: "Maximum drawdown",
    detail: "Largest observed peak-to-trough decline.",
  },
  annualized_volatility: {
    label: "Annualized volatility",
    detail: "How widely daily returns fluctuated over the report interval.",
  },
  information_ratio: {
    label: "Information ratio",
    detail: "Consistency of daily active return relative to tracking error.",
  },
  beta: {
    label: "Beta",
    detail: "Sensitivity to moves in the configured benchmark proxy.",
  },
};

const PAIRED_STAT_KEYS = new Set(["sharpe", "max_drawdown", "annualized_volatility"]);

const POSITIVE_ABOVE_ZERO_STAT_KEYS = new Set(["active_return", "alpha", "information_ratio"]);

const PAIRED_STAT_DIRECTIONS: Record<string, "higher" | "lower"> = {
  sharpe: "higher",
  max_drawdown: "higher",
  annualized_volatility: "lower",
};

const RELATIVE_RESULT_KEYS = new Set([
  "active_return",
  "alpha",
  "beta",
  "correlation",
  "r_squared",
  "information_ratio",
  "rolling_beta",
  "treynor_ratio",
]);

const SHARED_ASSUMPTION_KEYS = new Set(["risk_free_rate_assumption"]);

type MetricDropTarget = {
  key: string;
  placement: "before" | "after";
};

type RowDragOverlayState = {
  key: string;
  height: number;
  left: number;
  top: number;
  width: number;
};

function normalizeSearchText(value: string): string {
  return value.toLowerCase().replaceAll("_", " ").replace(/[^a-z0-9]+/g, " ").trim();
}

function editDistance(left: string, right: string): number {
  const previous = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let leftIndex = 1; leftIndex <= left.length; leftIndex += 1) {
    const current = [leftIndex];
    for (let rightIndex = 1; rightIndex <= right.length; rightIndex += 1) {
      const substitution = previous[rightIndex - 1] + (left[leftIndex - 1] === right[rightIndex - 1] ? 0 : 1);
      current[rightIndex] = Math.min(
        previous[rightIndex] + 1,
        current[rightIndex - 1] + 1,
        substitution,
      );
    }
    previous.splice(0, previous.length, ...current);
  }
  return previous[right.length];
}

function subsequencePenalty(needle: string, haystack: string): number | null {
  let matchedAt = -1;
  let gapPenalty = 0;
  for (const character of needle) {
    const next = haystack.indexOf(character, matchedAt + 1);
    if (next === -1) return null;
    if (matchedAt >= 0) gapPenalty += next - matchedAt - 1;
    matchedAt = next;
  }
  return gapPenalty;
}

function fuzzyTokenScore(token: string, field: string): number | null {
  if (field === token) return 0;
  if (field.startsWith(token)) return 2;
  const substringIndex = field.indexOf(token);
  if (substringIndex >= 0) return 4 + substringIndex / 100;

  const words = field.split(" ").filter(Boolean);
  const threshold = token.length <= 4 ? 1 : Math.max(1, Math.floor(token.length * 0.25));
  const closestWordDistance = Math.min(...words.map((word) => editDistance(token, word)));
  if (closestWordDistance <= threshold) return 12 + closestWordDistance;

  if (token.length >= 3) {
    const penalty = subsequencePenalty(token, field);
    if (penalty != null && penalty <= Math.max(3, token.length)) return 20 + penalty;
  }
  return null;
}

function fuzzyMetricScore(metric: TearSheetMetric, rawQuery: string): number | null {
  const query = normalizeSearchText(rawQuery);
  if (!query) return null;
  const fields = [metric.label, metric.key, metric.group, metric.detail].map(normalizeSearchText);
  const tokens = query.split(" ").filter(Boolean);
  let total = 0;
  for (const token of tokens) {
    const fieldScores = fields.map((field, fieldIndex) => {
      const score = fuzzyTokenScore(token, field);
      return score == null ? null : score + fieldIndex * 3;
    }).filter((score): score is number => score != null);
    if (!fieldScores.length) return null;
    total += Math.min(...fieldScores);
  }
  return total;
}

function isRelativeResultMetric(metric: TearSheetMetric): boolean {
  return metric.group === "relative" || RELATIVE_RESULT_KEYS.has(metric.key);
}

function gateRelativeMetric(
  metric: TearSheetMetric,
  comparisonAvailable: boolean,
): TearSheetMetric {
  if (comparisonAvailable || !isRelativeResultMetric(metric)) return metric;
  return { ...metric, value: null, status: "missing_benchmark" };
}

function KeyStatIcon({ metricKey }: { metricKey: string }) {
  if (metricKey === "active_return") return <TrendingUp size={23} />;
  if (metricKey === "alpha") return <span aria-hidden="true">α</span>;
  if (metricKey === "sharpe") return <ShieldCheck size={22} />;
  if (metricKey === "max_drawdown") return <TrendingDown size={23} />;
  if (metricKey === "annualized_volatility") return <Activity size={22} />;
  if (metricKey === "information_ratio") return <BarChart3 size={22} />;
  return <span aria-hidden="true">β</span>;
}

type KeyStatValueTone = "positive" | "negative" | "neutral" | "unavailable";

function keyStatValueTone(
  metric: TearSheetMetric,
  benchmarkMetric?: TearSheetMetric,
): KeyStatValueTone {
  if (metric.status !== "available" || metric.value == null) return "unavailable";

  let referenceValue: number;
  let favorableDirection: "higher" | "lower";
  if (POSITIVE_ABOVE_ZERO_STAT_KEYS.has(metric.key)) {
    referenceValue = 0;
    favorableDirection = "higher";
  } else {
    const pairedDirection = PAIRED_STAT_DIRECTIONS[metric.key];
    if (!pairedDirection || benchmarkMetric?.status !== "available" || benchmarkMetric.value == null) {
      return "neutral";
    }
    referenceValue = benchmarkMetric.value;
    favorableDirection = pairedDirection;
  }

  if (metric.value === referenceValue) return "neutral";
  const favorable = favorableDirection === "higher"
    ? metric.value > referenceValue
    : metric.value < referenceValue;
  return favorable ? "positive" : "negative";
}

export function PerformanceKeyStatistics({
  metrics,
  benchmarkMetrics,
  benchmarkLabel,
  comparisonAvailable,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  benchmarkLabel: string;
  comparisonAvailable: boolean;
}) {
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  const keyMetrics = orderTearSheetMetrics(metrics).filter((metric) => isCoreDecisionMetric(metric.key));

  return (
    <div className="key-stat-list" role="list" aria-label={`Key statistics versus ${benchmarkLabel}`}>
      {keyMetrics.map((metric) => {
        const displayedMetric = gateRelativeMetric(metric, comparisonAvailable);
        const presentation = KEY_STAT_PRESENTATION[metric.key] ?? {
          label: metric.label,
          detail: hideMarketDataVendor(metric.detail),
        };
        const benchmarkMetric = PAIRED_STAT_KEYS.has(metric.key)
          ? benchmarkByKey.get(metric.key)
          : undefined;
        const valueTone = keyStatValueTone(displayedMetric, benchmarkMetric);
        const valueClass = valueTone === "neutral"
          ? "key-stat-value"
          : `key-stat-value key-stat-value--${valueTone}`;
        return (
          <div className="key-stat-row" role="listitem" key={metric.key}>
            <div className="key-stat-icon"><KeyStatIcon metricKey={metric.key} /></div>
            <div className="key-stat-copy">
              <strong>{presentation.label}</strong>
              <p>{presentation.detail}</p>
              {benchmarkMetric?.status === "available" && (
                <span>{benchmarkLabel}: {formatTearSheetValue(benchmarkMetric.value, benchmarkMetric.format)}</span>
              )}
            </div>
            <div className={valueClass} data-tone={valueTone}>
              <strong>{displayedMetric.status === "available" ? formatTearSheetValue(displayedMetric.value, displayedMetric.format) : "—"}</strong>
              {displayedMetric.status !== "available" && <span>{tearSheetStatusLabel(displayedMetric.status)}</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function MetricValue({ metric }: { metric?: TearSheetMetric }) {
  if (!metric) return <span className="metric-comparison-empty">—</span>;
  return (
    <>
      <strong>{formatTearSheetValue(metric.value, metric.format)}</strong>
      {metric.status !== "available" && <span>{tearSheetStatusLabel(metric.status)}</span>}
    </>
  );
}

export function PerformanceMetricCatalog({
  metrics,
  benchmarkMetrics,
  strategyLabel,
  benchmarkLabel,
  showCore = true,
  comparisonAvailable = true,
  variant = "catalog",
  selectedMetricKeys,
  onSelectedMetricKeysChange,
  passiveMetrics = [],
  passiveScope,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
  showCore?: boolean;
  comparisonAvailable?: boolean;
  variant?: "catalog" | "rail";
  selectedMetricKeys?: string[];
  onSelectedMetricKeysChange?: (keys: string[]) => void;
  passiveMetrics?: TearSheetMetric[];
  passiveScope?: string;
}) {
  const searchInputId = useId();
  const searchHelpId = useId();
  const searchListboxId = useId();
  const reorderHelpId = useId();
  const searchControlRef = useRef<HTMLDivElement>(null);
  const metricTableRef = useRef<HTMLTableElement>(null);
  const draggedMetricKeyRef = useRef<string | null>(null);
  const draggedRowMetricKeyRef = useRef<string | null>(null);
  const rowDragPointerIdRef = useRef<number | null>(null);
  const globalRowPointerMoveRef = useRef<(event: PointerEvent) => void>(() => undefined);
  const globalRowPointerEndRef = useRef<(event: PointerEvent) => void>(() => undefined);
  const globalRowDragCancelRef = useRef<() => void>(() => undefined);
  const rowDragOverlayRef = useRef<HTMLDivElement>(null);
  const rowDragPointerOffsetRef = useRef({ x: 0, y: 0 });
  const pendingOverlayPositionRef = useRef<{ left: number; top: number } | null>(null);
  const overlayAnimationFrameRef = useRef<number | null>(null);
  const rowPositionsBeforeReorderRef = useRef<Map<string, DOMRect> | null>(null);
  const [internalSelectedMetricKeys, setInternalSelectedMetricKeys] = useState<string[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [activeSearchIndex, setActiveSearchIndex] = useState(0);
  const [draggedMetricKey, setDraggedMetricKey] = useState<string | null>(null);
  const [draggedRowMetricKey, setDraggedRowMetricKey] = useState<string | null>(null);
  const [rowDragOverlay, setRowDragOverlay] = useState<RowDragOverlayState | null>(null);
  const [rowDropTarget, setRowDropTarget] = useState<MetricDropTarget | null>(null);
  const [reorderAnnouncement, setReorderAnnouncement] = useState("");
  const selectedKeys = selectedMetricKeys ?? internalSelectedMetricKeys;
  const updateSelectedKeys = onSelectedMetricKeysChange ?? setInternalSelectedMetricKeys;
  const selectedKeySignature = selectedKeys.join("|");

  useEffect(() => {
    const handlePointerMove = (event: PointerEvent) => globalRowPointerMoveRef.current(event);
    const handlePointerEnd = (event: PointerEvent) => globalRowPointerEndRef.current(event);
    const handleWindowBlur = () => globalRowDragCancelRef.current();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") globalRowDragCancelRef.current();
    };
    const handleVisibilityChange = () => {
      if (document.hidden) globalRowDragCancelRef.current();
    };

    window.addEventListener("pointermove", handlePointerMove, true);
    window.addEventListener("pointerup", handlePointerEnd, true);
    window.addEventListener("pointercancel", handlePointerEnd, true);
    window.addEventListener("blur", handleWindowBlur);
    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () => {
      window.removeEventListener("pointermove", handlePointerMove, true);
      window.removeEventListener("pointerup", handlePointerEnd, true);
      window.removeEventListener("pointercancel", handlePointerEnd, true);
      window.removeEventListener("blur", handleWindowBlur);
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, []);

  useLayoutEffect(() => {
    const previousPositions = rowPositionsBeforeReorderRef.current;
    rowPositionsBeforeReorderRef.current = null;
    if (!previousPositions || !metricTableRef.current || !draggedRowMetricKeyRef.current) return;
    if (typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    metricTableRef.current.querySelectorAll<HTMLElement>("[data-metric-row-key]").forEach((row) => {
      const metricKey = row.dataset.metricRowKey;
      const previousRect = metricKey ? previousPositions.get(metricKey) : undefined;
      if (!previousRect || typeof row.animate !== "function") return;
      const nextRect = row.getBoundingClientRect();
      const verticalDelta = previousRect.top - nextRect.top;
      if (Math.abs(verticalDelta) < 1) return;
      row.animate(
        [
          { transform: `translate3d(0, ${verticalDelta}px, 0)` },
          { transform: "translate3d(0, 0, 0)" },
        ],
        { duration: 180, easing: "cubic-bezier(0.2, 0.8, 0.2, 1)" },
      );
    });
  }, [selectedKeySignature]);

  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  const passiveByKey = new Map(passiveMetrics.map((metric) => [metric.key, metric]));
  const hasPassive = passiveMetrics.length > 0;
  // benchmark_return is retained in the analytics contract for compatibility, but
  // benchmark cumulative_return already supplies the like-for-like comparison value.
  const displayedMetrics = orderTearSheetMetrics(metrics.filter(
    (metric) => metric.key !== "benchmark_return",
  ));
  const displayedMetricByKey = new Map(displayedMetrics.map((metric) => [metric.key, metric]));
  const coreMetrics = displayedMetrics.filter((metric) => isCoreDecisionMetric(metric.key));
  const supportingMetrics = displayedMetrics.filter(
    (metric) => !isCoreDecisionMetric(metric.key),
  );
  const displayedMetricKeys = new Set(displayedMetrics.map((metric) => metric.key));
  const activeSelectedKeys = selectedKeys.filter((key) => displayedMetricKeys.has(key));
  const selectedKeySet = new Set(activeSelectedKeys);
  const filteredMetrics = activeSelectedKeys.length
    ? activeSelectedKeys
      .map((key) => displayedMetricByKey.get(key))
      .filter((metric): metric is TearSheetMetric => metric != null)
    : displayedMetrics;
  const matchingMetrics = searchQuery.trim()
    ? displayedMetrics
      .map((metric, sourceIndex) => ({ metric, sourceIndex, score: fuzzyMetricScore(metric, searchQuery) }))
      .filter((result): result is { metric: TearSheetMetric; sourceIndex: number; score: number } => result.score != null)
      .sort((left, right) => left.score - right.score || left.sourceIndex - right.sourceIndex)
    : [];
  const availableSearchResults = matchingMetrics
    .filter(({ metric }) => !selectedKeySet.has(metric.key))
    .slice(0, 8);
  const activeResult = availableSearchResults[activeSearchIndex];

  function pinMetric(metricKey: string) {
    if (!selectedKeySet.has(metricKey)) updateSelectedKeys([...activeSelectedKeys, metricKey]);
    setSearchQuery("");
    setSearchOpen(false);
    setActiveSearchIndex(0);
  }

  function removeMetric(metricKey: string) {
    updateSelectedKeys(activeSelectedKeys.filter((key) => key !== metricKey));
  }

  function clearAllMetrics() {
    updateSelectedKeys([]);
    setSearchQuery("");
    setSearchOpen(false);
    setActiveSearchIndex(0);
  }

  function reorderMetric(metricKey: string, targetIndex: number): number | null {
    const currentIndex = activeSelectedKeys.indexOf(metricKey);
    if (currentIndex < 0 || activeSelectedKeys.length < 2) return null;
    const nextKeys = [...activeSelectedKeys];
    nextKeys.splice(currentIndex, 1);
    const boundedIndex = Math.max(0, Math.min(targetIndex, nextKeys.length));
    nextKeys.splice(boundedIndex, 0, metricKey);
    if (boundedIndex === currentIndex) return currentIndex;
    updateSelectedKeys(nextKeys);
    return boundedIndex;
  }

  function announceMetricPosition(metricKey: string, prefix = "Moved") {
    const metric = displayedMetricByKey.get(metricKey);
    const position = activeSelectedKeys.indexOf(metricKey);
    if (!metric || position < 0) return;
    setReorderAnnouncement(`${prefix} ${metric.label} to position ${position + 1} of ${activeSelectedKeys.length}.`);
  }

  function handleReorderKeyDown(
    event: React.KeyboardEvent<HTMLButtonElement>,
    metricKey: string,
  ) {
    const currentIndex = activeSelectedKeys.indexOf(metricKey);
    if (currentIndex < 0 || activeSelectedKeys.length < 2) return;
    let targetIndex: number | null = null;
    if (event.key === "ArrowLeft" || event.key === "ArrowUp") targetIndex = currentIndex - 1;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") targetIndex = currentIndex + 1;
    if (event.key === "Home") targetIndex = 0;
    if (event.key === "End") targetIndex = activeSelectedKeys.length - 1;
    if (targetIndex == null) return;
    event.preventDefault();
    const movedTo = reorderMetric(metricKey, targetIndex);
    const metric = displayedMetricByKey.get(metricKey);
    if (!metric || movedTo == null) return;
    setReorderAnnouncement(
      movedTo === currentIndex
        ? `${metric.label} is already at position ${currentIndex + 1} of ${activeSelectedKeys.length}.`
        : `Moved ${metric.label} to position ${movedTo + 1} of ${activeSelectedKeys.length}.`,
    );
  }

  function handleReorderPointerDown(
    event: React.PointerEvent<HTMLButtonElement>,
    metricKey: string,
  ) {
    if (activeSelectedKeys.length < 2) return;
    event.currentTarget.focus();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    draggedMetricKeyRef.current = metricKey;
    setDraggedMetricKey(metricKey);
    announceMetricPosition(metricKey, "Picked up");
  }

  function handleReorderPointerMove(
    event: React.PointerEvent<HTMLButtonElement>,
    metricKey: string,
  ) {
    if (draggedMetricKeyRef.current !== metricKey) return;
    const targetChip = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>("[data-metric-key]");
    const targetKey = targetChip?.dataset.metricKey;
    if (!targetKey || targetKey === metricKey) return;
    const sourceIndex = activeSelectedKeys.indexOf(metricKey);
    const targetIndex = activeSelectedKeys.indexOf(targetKey);
    if (sourceIndex < 0 || targetIndex < 0) return;
    const targetRect = targetChip.getBoundingClientRect();
    const destinationIndex = dropDestinationIndex(
      sourceIndex,
      targetIndex,
      pointerPlacement({ x: event.clientX, y: event.clientY }, targetRect),
    );
    const movedTo = reorderMetric(metricKey, destinationIndex);
    const metric = displayedMetricByKey.get(metricKey);
    if (metric && movedTo != null && movedTo !== sourceIndex) {
      setReorderAnnouncement(`Moved ${metric.label} to position ${movedTo + 1} of ${activeSelectedKeys.length}.`);
    }
  }

  function finishReorderPointer(
    event: React.PointerEvent<HTMLButtonElement>,
    metricKey: string,
  ) {
    if (draggedMetricKeyRef.current !== metricKey) return;
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    draggedMetricKeyRef.current = null;
    setDraggedMetricKey(null);
    announceMetricPosition(metricKey, "Placed");
  }

  function handleRowPointerDown(
    event: React.PointerEvent<HTMLButtonElement>,
    metricKey: string,
  ) {
    if (activeSelectedKeys.length < 2) return;
    const sourceRow = event.currentTarget.closest("tr");
    if (!sourceRow) return;
    const sourceRect = sourceRow.getBoundingClientRect();
    event.preventDefault();
    event.currentTarget.focus();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    rowDragPointerOffsetRef.current = {
      x: event.clientX - sourceRect.left,
      y: event.clientY - sourceRect.top,
    };
    draggedRowMetricKeyRef.current = metricKey;
    rowDragPointerIdRef.current = event.pointerId;
    setDraggedRowMetricKey(metricKey);
    setRowDragOverlay({
      key: metricKey,
      height: sourceRect.height,
      left: sourceRect.left,
      top: sourceRect.top,
      width: sourceRect.width,
    });
    setRowDropTarget(null);
    announceMetricPosition(metricKey, "Picked up");
  }

  function captureRowPositions(): Map<string, DOMRect> {
    const positions = new Map<string, DOMRect>();
    metricTableRef.current?.querySelectorAll<HTMLElement>("[data-metric-row-key]").forEach((row) => {
      const metricKey = row.dataset.metricRowKey;
      if (metricKey) positions.set(metricKey, row.getBoundingClientRect());
    });
    return positions;
  }

  function moveRowDragOverlay(clientX: number, clientY: number) {
    pendingOverlayPositionRef.current = {
      left: clientX - rowDragPointerOffsetRef.current.x,
      top: clientY - rowDragPointerOffsetRef.current.y,
    };
    if (overlayAnimationFrameRef.current != null) return;

    const updateOverlayPosition = () => {
      overlayAnimationFrameRef.current = null;
      const nextPosition = pendingOverlayPositionRef.current;
      if (!nextPosition || !rowDragOverlayRef.current) return;
      const overlayRect = rowDragOverlayRef.current.getBoundingClientRect();
      const left = Math.max(8, Math.min(nextPosition.left, window.innerWidth - overlayRect.width - 8));
      const top = Math.max(8, Math.min(nextPosition.top, window.innerHeight - overlayRect.height - 8));
      rowDragOverlayRef.current.style.transform = `translate3d(${left}px, ${top}px, 0)`;
    };
    if (typeof window.requestAnimationFrame === "function") {
      overlayAnimationFrameRef.current = window.requestAnimationFrame(updateOverlayPosition);
    } else {
      updateOverlayPosition();
    }
  }

  function updateRowDrag(
    clientX: number,
    clientY: number,
    metricKey: string,
  ) {
    if (draggedRowMetricKeyRef.current !== metricKey) return;
    moveRowDragOverlay(clientX, clientY);
    const targetRow = document.elementFromPoint(clientX, clientY)?.closest<HTMLElement>("[data-metric-row-key]");
    const targetKey = targetRow?.dataset.metricRowKey;
    if (!targetKey || targetKey === metricKey) return;
    const sourceIndex = activeSelectedKeys.indexOf(metricKey);
    const targetIndex = activeSelectedKeys.indexOf(targetKey);
    if (sourceIndex < 0 || targetIndex < 0) return;
    const targetRect = targetRow.getBoundingClientRect();
    const placement: MetricDropTarget["placement"] = clientY >= targetRect.top + targetRect.height / 2
      ? "after"
      : "before";
    setRowDropTarget((currentTarget) => (
      currentTarget?.key === targetKey && currentTarget.placement === placement
        ? currentTarget
        : { key: targetKey, placement }
    ));
    const destinationIndex = dropDestinationIndex(sourceIndex, targetIndex, placement);
    if (destinationIndex !== sourceIndex) {
      rowPositionsBeforeReorderRef.current = captureRowPositions();
    }
    const movedTo = reorderMetric(
      metricKey,
      destinationIndex,
    );
    const metric = displayedMetricByKey.get(metricKey);
    if (metric && movedTo != null && movedTo !== sourceIndex) {
      setReorderAnnouncement(`Moved ${metric.label} to position ${movedTo + 1} of ${activeSelectedKeys.length}.`);
    }
  }

  function finishRowDrag(metricKey: string) {
    if (draggedRowMetricKeyRef.current !== metricKey) return;
    draggedRowMetricKeyRef.current = null;
    rowDragPointerIdRef.current = null;
    pendingOverlayPositionRef.current = null;
    if (overlayAnimationFrameRef.current != null) {
      window.cancelAnimationFrame?.(overlayAnimationFrameRef.current);
      overlayAnimationFrameRef.current = null;
    }
    setDraggedRowMetricKey(null);
    setRowDragOverlay(null);
    setRowDropTarget(null);
    announceMetricPosition(metricKey, "Placed");
  }

  globalRowPointerMoveRef.current = (event) => {
    const metricKey = draggedRowMetricKeyRef.current;
    if (!metricKey || rowDragPointerIdRef.current !== event.pointerId) return;
    if (event.pointerType === "mouse" && event.buttons === 0) {
      finishRowDrag(metricKey);
      return;
    }
    updateRowDrag(event.clientX, event.clientY, metricKey);
  };
  globalRowPointerEndRef.current = (event) => {
    const metricKey = draggedRowMetricKeyRef.current;
    if (!metricKey || rowDragPointerIdRef.current !== event.pointerId) return;
    finishRowDrag(metricKey);
  };
  globalRowDragCancelRef.current = () => {
    const metricKey = draggedRowMetricKeyRef.current;
    if (metricKey) finishRowDrag(metricKey);
  };

  function handleSearchKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") {
      setSearchOpen(false);
      return;
    }
    if (!availableSearchResults.length) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setSearchOpen(true);
      setActiveSearchIndex((index) => (index + 1) % availableSearchResults.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setSearchOpen(true);
      setActiveSearchIndex((index) => (index - 1 + availableSearchResults.length) % availableSearchResults.length);
    } else if (event.key === "Enter" && searchOpen && activeResult) {
      event.preventDefault();
      pinMetric(activeResult.metric.key);
    }
  }

  function metricRows(items: TearSheetMetric[], reorderRows = false) {
    return items.map((metric, index) => {
      const core = isCoreDecisionMetric(metric.key);
      const displayedMetric = gateRelativeMetric(metric, comparisonAvailable);
      const pairedMetric = comparisonAvailable ? benchmarkByKey.get(metric.key) : undefined;
      const passiveMetric = hasPassive ? passiveByKey.get(metric.key) : undefined;
      const relationResult = comparisonAvailable && isRelativeResultMetric(metric);
      const sharedAssumption = comparisonAvailable && SHARED_ASSUMPTION_KEYS.has(metric.key);
      const unavailable = ((relationResult || sharedAssumption) && !hasPassive) || !comparisonAvailable
        ? displayedMetric.status !== "available"
        : displayedMetric.status !== "available"
          && (!pairedMetric || pairedMetric.status !== "available")
          && (!passiveMetric || passiveMetric.status !== "available");
      const classNames = [
        "metric-comparison-row",
        core ? "metric-comparison-row--core" : "",
        unavailable ? "metric-comparison-row--unavailable" : "",
        draggedRowMetricKey === metric.key ? "metric-comparison-row--dragging" : "",
        rowDropTarget?.key === metric.key ? `metric-comparison-row--drop-${rowDropTarget.placement}` : "",
      ].filter(Boolean).join(" ");
      return (
        <tr
          className={classNames}
          data-metric-row-key={reorderRows ? metric.key : undefined}
          key={metric.key}
        >
          <th
            className={reorderRows ? "metric-comparison-row-heading metric-comparison-row-heading--reorderable" : "metric-comparison-row-heading"}
            scope="row"
            title={hideMarketDataVendor(metric.detail)}
          >
            {metric.label}<span>{hideMarketDataVendor(metric.detail)}</span>
            {reorderRows && (
              <button
                className="metric-comparison-row-handle"
                type="button"
                aria-label={`Reorder ${metric.label} row, position ${index + 1} of ${items.length}`}
                aria-describedby={reorderHelpId}
                title="Drag row to reorder"
                disabled={items.length < 2}
                onKeyDown={(event) => handleReorderKeyDown(event, metric.key)}
                onPointerDown={(event) => handleRowPointerDown(event, metric.key)}
              >
                <GripVertical size={15} aria-hidden="true" />
              </button>
            )}
          </th>
          {!comparisonAvailable ? (
            <td data-label={strategyLabel}><MetricValue metric={displayedMetric} /></td>
          ) : (relationResult || sharedAssumption) && !hasPassive ? (
            <td
              className="metric-comparison-context-value"
              colSpan={2}
              data-label={relationResult ? `Strategy vs ${benchmarkLabel}` : "Shared assumption"}
            >
              <span className="metric-comparison-context-label">
                {relationResult ? `Strategy vs ${benchmarkLabel}` : "Shared assumption"}
              </span>
              <MetricValue metric={displayedMetric} />
            </td>
          ) : (
            <>
              <td data-label={benchmarkLabel}><MetricValue metric={pairedMetric} /></td>
              {hasPassive && <td data-label="Passive replica"><MetricValue metric={passiveMetric} /></td>}
              <td data-label={strategyLabel}><MetricValue metric={displayedMetric} /></td>
            </>
          )}
        </tr>
      );
    });
  }

  function metricTable(
    items: TearSheetMetric[],
    core: boolean,
    ariaLabel: string,
    caption: string,
    supportingItems: TearSheetMetric[] = [],
    reorderRows = false,
  ) {
    return (
      <div
        className={variant === "rail" ? "metric-comparison-scroll metric-comparison-scroll--rail" : "metric-comparison-scroll"}
        tabIndex={variant === "rail" ? undefined : 0}
        aria-label={variant === "rail" ? undefined : `Scrollable ${ariaLabel.toLowerCase()}`}
      >
        <table ref={variant === "rail" ? metricTableRef : undefined} className={variant === "rail" ? `metric-comparison-table metric-comparison-table--rail${comparisonAvailable ? "" : " metric-comparison-table--strategy-only"}${hasPassive ? " metric-comparison-table--four-column" : ""}${draggedRowMetricKey ? " metric-comparison-table--row-dragging" : ""}` : `metric-comparison-table${hasPassive ? " metric-comparison-table--four-column" : ""}`} aria-label={ariaLabel}>
          <caption className="sr-only">{caption}</caption>
          <colgroup>{comparisonAvailable ? <><col /><col />{hasPassive && <col />}<col /></> : <><col /><col /></>}</colgroup>
          <thead>
            <tr><th scope="col">Metric</th>{comparisonAvailable && <th scope="col">Benchmark</th>}{hasPassive && <th scope="col">Passive comparison</th>}<th scope="col">Strategy</th></tr>
            <tr className="metric-comparison-labels"><th aria-hidden="true" />{comparisonAvailable && <th scope="col">{benchmarkLabel}</th>}{hasPassive && <th scope="col">Passive replica</th>}<th scope="col">{strategyLabel}</th></tr>
          </thead>
          <tbody className={core ? "metric-comparison-group metric-comparison-group--core" : "metric-comparison-group"}>
            {metricRows(items, reorderRows)}
          </tbody>
          {supportingItems.length > 0 && (
            <tbody className="metric-comparison-group metric-comparison-group--supporting">
              <tr className="metric-comparison-group-heading"><th colSpan={comparisonAvailable ? (hasPassive ? 4 : 3) : 2} scope="rowgroup">Supporting diagnostics</th></tr>
              {metricRows(supportingItems)}
            </tbody>
          )}
        </table>
      </div>
    );
  }

  if (variant === "rail") {
    const resultsVisible = searchOpen && Boolean(searchQuery.trim());
    const activeOptionId = resultsVisible && activeResult
      ? `${searchListboxId}-option-${activeResult.metric.key}`
      : undefined;
    const overlayMetric = rowDragOverlay ? displayedMetricByKey.get(rowDragOverlay.key) : undefined;
    const displayedOverlayMetric = overlayMetric ? gateRelativeMetric(overlayMetric, comparisonAvailable) : undefined;
    const overlayPairedMetric = overlayMetric && comparisonAvailable ? benchmarkByKey.get(overlayMetric.key) : undefined;
    const overlayPassiveMetric = overlayMetric && hasPassive ? passiveByKey.get(overlayMetric.key) : undefined;
    const overlayIsRelativeResult = Boolean(overlayMetric && comparisonAvailable && isRelativeResultMetric(overlayMetric));
    const overlayIsSharedAssumption = Boolean(overlayMetric && comparisonAvailable && SHARED_ASSUMPTION_KEYS.has(overlayMetric.key));
    return (
      <>
      <div className="performance-metric-rail">
        {hasPassive && passiveScope && <p className="full-metric-comparison__scope">{passiveScope}</p>}
        {comparisonAvailable ? (
          <p className="metric-priority-note">Core decision metrics lead; every supported diagnostic follows in the same benchmark-to-strategy view.</p>
        ) : (
          <p className="metric-comparison-unavailable"><strong>Benchmark comparison unavailable.</strong></p>
        )}
        <div className="metric-view-controls">
          <div
            className="metric-search-control"
            ref={searchControlRef}
            onBlur={(event) => {
              if (!searchControlRef.current?.contains(event.relatedTarget as Node | null)) setSearchOpen(false);
            }}
          >
            <label htmlFor={searchInputId}>Find metrics</label>
            <div className="metric-search-input-shell">
              <Search size={17} aria-hidden="true" />
              <input
                id={searchInputId}
                type="search"
                role="combobox"
                aria-autocomplete="list"
                aria-expanded={resultsVisible}
                aria-controls={resultsVisible && availableSearchResults.length ? searchListboxId : undefined}
                aria-activedescendant={activeOptionId}
                aria-describedby={searchHelpId}
                autoComplete="off"
                placeholder="Search by name or concept…"
                value={searchQuery}
                onChange={(event) => {
                  setSearchQuery(event.target.value);
                  setSearchOpen(Boolean(event.target.value.trim()));
                  setActiveSearchIndex(0);
                }}
                onFocus={() => setSearchOpen(Boolean(searchQuery.trim()))}
                onKeyDown={handleSearchKeyDown}
              />
              {searchQuery && (
                <button
                  className="metric-search-clear"
                  type="button"
                  aria-label="Clear metric search"
                  onClick={() => {
                    setSearchQuery("");
                    setSearchOpen(false);
                    setActiveSearchIndex(0);
                  }}
                >
                  <X size={15} />
                </button>
              )}
            </div>
            <p id={searchHelpId}>Type to find a metric. Drag chips or table rows to set order.</p>
            {resultsVisible && availableSearchResults.length > 0 && (
              <div className="metric-search-results" id={searchListboxId} role="listbox" aria-label="Matching performance metrics">
                {availableSearchResults.map(({ metric }, index) => (
                  <button
                    className={index === activeSearchIndex ? "metric-search-result metric-search-result--active" : "metric-search-result"}
                    id={`${searchListboxId}-option-${metric.key}`}
                    key={metric.key}
                    type="button"
                    role="option"
                    aria-selected="false"
                    tabIndex={-1}
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => pinMetric(metric.key)}
                  >
                    <span><strong>{metric.label}</strong><small>{metric.group} · {hideMarketDataVendor(metric.detail)}</small></span>
                    <Plus size={16} aria-hidden="true" />
                  </button>
                ))}
              </div>
            )}
            {resultsVisible && availableSearchResults.length === 0 && (
              <div className="metric-search-empty" role="status">
                {matchingMetrics.length ? "All matching metrics are already pinned." : "No metrics match that search."}
              </div>
            )}
          </div>

          <div className="metric-filter-summary">
            <span aria-live="polite">
              {activeSelectedKeys.length
                ? `Showing ${activeSelectedKeys.length} of ${displayedMetrics.length} metrics`
                : `Showing all ${displayedMetrics.length} metrics`}
            </span>
            {activeSelectedKeys.length > 0 && <button type="button" onClick={clearAllMetrics}>Clear all</button>}
          </div>

          {activeSelectedKeys.length > 0 && (
            <div
              className={draggedMetricKey ? "metric-filter-chips metric-filter-chips--dragging" : "metric-filter-chips"}
              aria-label="Pinned performance metrics"
              role="list"
            >
              <span className="sr-only" id={reorderHelpId}>Drag to reorder. Use arrow keys to move one position, or Home and End to move to the beginning or end.</span>
              <span className="sr-only" aria-live="polite">{reorderAnnouncement}</span>
              {activeSelectedKeys.map((key, index) => {
                const metric = displayedMetricByKey.get(key);
                if (!metric) return null;
                return (
                  <span
                    className={draggedMetricKey === key ? "metric-filter-chip metric-filter-chip--dragging" : "metric-filter-chip"}
                    data-metric-key={key}
                    key={key}
                    role="listitem"
                  >
                    <button
                      className="metric-filter-chip-handle"
                      type="button"
                      aria-label={`Reorder ${metric.label}, position ${index + 1} of ${activeSelectedKeys.length}`}
                      aria-describedby={reorderHelpId}
                      title="Drag to reorder"
                      disabled={activeSelectedKeys.length < 2}
                      onKeyDown={(event) => handleReorderKeyDown(event, key)}
                      onPointerDown={(event) => handleReorderPointerDown(event, key)}
                      onPointerMove={(event) => handleReorderPointerMove(event, key)}
                      onPointerUp={(event) => finishReorderPointer(event, key)}
                      onPointerCancel={(event) => finishReorderPointer(event, key)}
                    >
                      <GripVertical size={14} aria-hidden="true" />
                    </button>
                    <span className="metric-filter-chip-label">{metric.label}</span>
                    <button className="metric-filter-chip-remove" type="button" aria-label={`Remove ${metric.label} from view`} onClick={() => removeMetric(key)}><X size={13} /></button>
                  </span>
                );
              })}
            </div>
          )}
        </div>
        {metricTable(
          activeSelectedKeys.length ? filteredMetrics : coreMetrics,
          true,
          comparisonAvailable
            ? hasPassive
              ? `Full-period key performance metrics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}`
              : `All performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`
            : `All strategy performance metrics for ${strategyLabel}`,
          activeSelectedKeys.length
            ? "Selected performance metrics shown in the order set by the pinned metric chips."
            : comparisonAvailable
              ? "All available strategy and benchmark metrics, with relationship metrics presented as strategy-versus-benchmark results."
              : "Strategy performance metrics shown without a benchmark column because complete alignment is unavailable.",
          activeSelectedKeys.length ? [] : supportingMetrics,
          activeSelectedKeys.length > 0,
        )}
      </div>
      {rowDragOverlay && overlayMetric && displayedOverlayMetric && createPortal(
        <div
          aria-hidden="true"
          className={`metric-row-drag-overlay${comparisonAvailable ? "" : " metric-row-drag-overlay--strategy-only"}${hasPassive ? " metric-row-drag-overlay--four-column" : ""}`}
          data-testid="metric-row-drag-overlay"
          ref={rowDragOverlayRef}
          style={{
            height: rowDragOverlay.height,
            transform: `translate3d(${rowDragOverlay.left}px, ${rowDragOverlay.top}px, 0)`,
            width: rowDragOverlay.width,
          }}
        >
          <div className="metric-row-drag-card">
            <div className="metric-row-drag-copy">
              <span className="metric-row-drag-grip"><GripVertical size={16} /></span>
              <strong>{overlayMetric.label}</strong>
              <span>{hideMarketDataVendor(overlayMetric.detail)}</span>
            </div>
            {!comparisonAvailable ? (
              <div className="metric-row-drag-value"><MetricValue metric={displayedOverlayMetric} /></div>
            ) : (overlayIsRelativeResult || overlayIsSharedAssumption) && !hasPassive ? (
              <div className="metric-row-drag-value metric-row-drag-value--context">
                <small>{overlayIsRelativeResult ? `Strategy vs ${benchmarkLabel}` : "Shared assumption"}</small>
                <MetricValue metric={displayedOverlayMetric} />
              </div>
            ) : (
              <>
                <div className="metric-row-drag-value"><small>{benchmarkLabel}</small><MetricValue metric={overlayPairedMetric} /></div>
                {hasPassive && <div className="metric-row-drag-value"><small>Passive replica</small><MetricValue metric={overlayPassiveMetric} /></div>}
                <div className="metric-row-drag-value"><small>{strategyLabel}</small><MetricValue metric={displayedOverlayMetric} /></div>
              </>
            )}
          </div>
        </div>,
        document.body,
      )}
      </>
    );
  }

  return (
    <>
      {hasPassive && passiveScope && <p className="full-metric-comparison__scope">{passiveScope}</p>}
      {showCore && <p className="metric-priority-note">Start with relative edge, then compare risk-adjusted efficiency, drawdown, volatility, consistency, and benchmark sensitivity.</p>}
      {showCore && coreMetrics.length > 0 && metricTable(
        coreMetrics,
        true,
        hasPassive
          ? `Full-period key performance metrics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}`
          : `Key performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`,
        "Core performance metrics ordered by their relevance to deciding whether active management beat the passive benchmark.",
      )}
      {supportingMetrics.length > 0 && (
        <details className="supporting-metrics">
          <summary>Explore {supportingMetrics.length} supporting statistics</summary>
          {metricTable(
            supportingMetrics,
            false,
            hasPassive
              ? `Supporting performance diagnostics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}`
              : `Supporting performance diagnostics comparing ${benchmarkLabel} and ${strategyLabel}`,
            "Supporting risk, relationship, distribution, period-behavior, assumption, and unavailable metrics.",
          )}
        </details>
      )}
    </>
  );
}

export function PassiveReplicaMetricComparison({
  replica,
  strategyLabel,
  benchmarkLabel,
}: {
  replica: PassiveReplicaAnalysis;
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!replica.available || replica.comparison_metrics.length === 0) return null;
  const interval = replica.holdout_start_date && replica.holdout_end_date
    ? `${shortDate(replica.holdout_start_date)} – ${shortDate(replica.holdout_end_date)}`
    : "Held-out interval";

  return (
    <section className="passive-key-statistics" aria-labelledby="passive-key-statistics-heading">
      <div className="passive-key-statistics__heading">
        <span>Second benchmark</span>
        <h4 id="passive-key-statistics-heading">Held-out passive comparison</h4>
        <p>{interval} · {replica.holdout_observations} observations</p>
      </div>
      <div className="metric-comparison-scroll" tabIndex={0} aria-label="Scrollable held-out passive benchmark comparison">
        <table
          className="metric-comparison-table metric-comparison-table--four-column"
          aria-label={`Held-out key statistics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}`}
        >
          <caption className="sr-only">All three series use the same observations after the passive-replica weights were frozen.</caption>
          <colgroup><col /><col /><col /><col /></colgroup>
          <thead>
            <tr><th scope="col">Metric</th><th scope="col">Benchmark</th><th scope="col">Second benchmark</th><th scope="col">Strategy</th></tr>
            <tr className="metric-comparison-labels"><th aria-hidden="true" /><th scope="col">{benchmarkLabel}</th><th scope="col">Passive replica</th><th scope="col">{strategyLabel}</th></tr>
          </thead>
          <tbody>
            {replica.comparison_metrics.map((metric) => (
              <tr className="metric-comparison-row" key={metric.key}>
                <th scope="row" title={hideMarketDataVendor(metric.detail)}>{metric.label}<span>{hideMarketDataVendor(metric.detail)}</span></th>
                <td>{metric.benchmark_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.benchmark_value, metric.format)}</strong>}</td>
                <td>{metric.replica_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.replica_value, metric.format)}</strong>}</td>
                <td>{metric.portfolio_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.portfolio_value, metric.format)}</strong>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="passive-key-statistics__note">Identical held-out dates only. These values are intentionally separate from the full-period statistics above.</p>
    </section>
  );
}

import { useEffect, useRef, useState, type FormEvent } from "react";
import { CalendarDays, CircleAlert, RotateCcw } from "lucide-react";
import { resetHistoryWindow, updateHistoryWindow } from "../api";
import { shortDate } from "../lib/format";
import type { DashboardData } from "../types";

function PeriodChip({ start, end }: { start: string; end: string }) {
  return (
    <div className="period-chip" aria-label={`Report period ${shortDate(start)} through ${shortDate(end)}`}>
      <CalendarDays size={18} />
      <span>{shortDate(start)} – {shortDate(end)}</span>
    </div>
  );
}

export function HistoryWindowControl({
  data,
  onDashboardChange,
}: {
  data: DashboardData;
  onDashboardChange?: (next: DashboardData) => void;
}) {
  const window = data.history_window;
  const report = data.tear_sheet;
  const effectiveStart = window?.start_date ?? report.start_date;
  const effectiveEnd = window?.end_date ?? report.end_date;
  const [start, setStart] = useState(effectiveStart ?? "");
  const [end, setEnd] = useState(effectiveEnd ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const requestId = useRef(0);

  useEffect(() => {
    setStart(effectiveStart ?? "");
    setEnd(effectiveEnd ?? "");
  }, [effectiveStart, effectiveEnd]);
  useEffect(() => () => controller.current?.abort(), []);

  if (!window || !window.adjustable) {
    if (effectiveStart && effectiveEnd) return <PeriodChip start={effectiveStart} end={effectiveEnd} />;
    return null;
  }

  async function run(action: (signal: AbortSignal) => Promise<DashboardData>) {
    const request = ++requestId.current;
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setBusy(true);
    setError(null);
    try {
      const next = await action(abort.signal);
      if (request === requestId.current) onDashboardChange?.(next);
    } catch (reason) {
      if (abort.signal.aborted) return;
      if (request === requestId.current) {
        setError(reason instanceof Error ? reason.message : "Could not change the analysis window");
      }
    } finally {
      if (request === requestId.current) setBusy(false);
    }
  }

  function handleApply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!start || !end) {
      setError("Choose both a start and an end date.");
      return;
    }
    if (end <= start) {
      setError("The end date must come after the start date.");
      return;
    }
    void run((signal) => updateHistoryWindow(data.portfolio.id, { start_date: start, end_date: end }, signal));
  }

  const unchanged = start === (effectiveStart ?? "") && end === (effectiveEnd ?? "");
  const today = new Date().toISOString().slice(0, 10);

  return (
    <form className="history-window" onSubmit={handleApply} aria-label="Analysis window" noValidate>
      <div className="history-window__fields">
        <CalendarDays size={16} aria-hidden="true" />
        <label>
          <span>From</span>
          <input
            type="date"
            aria-label="Analysis window start date"
            value={start}
            max={end || today}
            disabled={busy}
            onChange={(event) => setStart(event.target.value)}
          />
        </label>
        <label>
          <span>To</span>
          <input
            type="date"
            aria-label="Analysis window end date"
            value={end}
            min={start || undefined}
            max={today}
            disabled={busy}
            onChange={(event) => setEnd(event.target.value)}
          />
        </label>
        <button type="submit" disabled={busy || unchanged}>
          {busy ? "Fetching…" : "Apply"}
        </button>
        {!window.is_default && (
          <button
            type="button"
            className="history-window__reset"
            disabled={busy}
            onClick={() => void run((signal) => resetHistoryWindow(data.portfolio.id, signal))}
          >
            <RotateCcw size={13} aria-hidden="true" />
            Reset to {shortDate(window.default_start_date)} – {shortDate(window.default_end_date)}
          </button>
        )}
      </div>
      <p className="history-window__detail" role="status">
        {effectiveStart && effectiveEnd ? `${shortDate(effectiveStart)} – ${shortDate(effectiveEnd)} · ` : ""}
        {window.detail}
      </p>
      {error && (
        <p className="history-window__error" role="alert">
          <CircleAlert size={14} aria-hidden="true" />
          {error}
        </p>
      )}
    </form>
  );
}

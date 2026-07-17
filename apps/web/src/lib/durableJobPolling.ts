export interface DurableJobStatus {
  status: "queued" | "running" | "paused" | "ready" | "blocked" | "failed";
  next_retry_at: string | null;
}

interface PollOptions<T extends DurableJobStatus> {
  signal: AbortSignal;
  defaultDelayMs: number;
  fetchNext: (current: T, signal: AbortSignal) => Promise<T>;
  accept: (current: T) => boolean;
  onUpdate: (current: T) => void;
}

export function durableJobIsActive(job: DurableJobStatus | null | undefined): boolean {
  return job?.status === "queued" || job?.status === "running" || job?.status === "paused";
}

export function durableJobPollDelay(
  job: DurableJobStatus,
  defaultDelayMs: number,
  now = Date.now(),
): number {
  if (job.status !== "paused" || !job.next_retry_at) return defaultDelayMs;
  const untilRetry = new Date(job.next_retry_at).getTime() - now;
  return Math.min(15_000, Math.max(1_000, untilRetry));
}

export function isAbortError(reason: unknown): boolean {
  return reason instanceof Error && reason.name === "AbortError";
}

function waitForNextPoll(
  job: DurableJobStatus,
  signal: AbortSignal,
  defaultDelayMs: number,
): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException("Request cancelled", "AbortError"));
      return;
    }
    const handleAbort = () => {
      window.clearTimeout(timer);
      reject(new DOMException("Request cancelled", "AbortError"));
    };
    const timer = window.setTimeout(() => {
      signal.removeEventListener("abort", handleAbort);
      resolve();
    }, durableJobPollDelay(job, defaultDelayMs));
    signal.addEventListener("abort", handleAbort, { once: true });
  });
}

export async function pollDurableJob<T extends DurableJobStatus>(
  initial: T,
  options: PollOptions<T>,
): Promise<T | null> {
  let current = initial;
  options.onUpdate(current);
  while (durableJobIsActive(current)) {
    await waitForNextPoll(current, options.signal, options.defaultDelayMs);
    current = await options.fetchNext(current, options.signal);
    if (!options.accept(current)) return null;
    options.onUpdate(current);
  }
  return current;
}

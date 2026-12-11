import { LoaderCircle } from "lucide-react";

/** Status card drawn over a dimmed region while a request or computation runs. */
export function BusyOverlay({
  title,
  detail,
  page = false,
  pinned = false,
}: {
  title: string;
  detail?: string;
  /** Fix the card to the viewport centre (whole-page loads). */
  page?: boolean;
  /** Keep the card near the top of a tall region instead of its centre, following the scroll. */
  pinned?: boolean;
}) {
  const card = (
    <div className={page ? "busy-overlay busy-overlay--page" : pinned ? "busy-overlay busy-overlay--pinned" : "busy-overlay"} role="status" aria-live="polite">
      <LoaderCircle className="busy-spin" size={20} aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        {detail && <span>{detail}</span>}
      </div>
    </div>
  );
  return pinned ? <div className="busy-pin">{card}</div> : card;
}

/** Shimmer placeholder rows shaped like a four-column table. */
export function SkeletonRows({ rows = 3, label }: { rows?: number; label: string }) {
  return (
    <div className="skeleton-rows" role="status" aria-busy="true" aria-label={label}>
      {Array.from({ length: rows }, (_, index) => (
        <div className="skeleton-rows__row" key={index} aria-hidden="true">
          <i className="skeleton" /><i className="skeleton" /><i className="skeleton" /><i className="skeleton" />
        </div>
      ))}
    </div>
  );
}

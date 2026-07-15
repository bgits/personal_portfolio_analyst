import { CircleHelp } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";

interface RiskMetricHelpProps {
  label: string;
  text: string;
}

interface RiskMetricTooltipPosition {
  left: number;
  side: "bottom" | "top";
  top: number;
  width: number;
}

export function RiskMetricHelp({ label, text }: RiskMetricHelpProps) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [visible, setVisible] = useState(false);
  const [position, setPosition] = useState<RiskMetricTooltipPosition>({
    left: 0,
    side: "top",
    top: 0,
    width: 280,
  });

  const updatePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;

    const rect = trigger.getBoundingClientRect();
    const viewportPadding = 16;
    const gap = 9;
    const width = Math.min(300, window.innerWidth - viewportPadding * 2);
    const left = Math.min(
      Math.max(rect.left + rect.width / 2 - width / 2, viewportPadding),
      window.innerWidth - width - viewportPadding,
    );
    const side = rect.top >= 110 ? "top" : "bottom";

    setPosition({
      left,
      side,
      top: side === "top" ? rect.top - gap : rect.bottom + gap,
      width,
    });
  }, []);

  function showTooltip() {
    updatePosition();
    setVisible(true);
  }

  useEffect(() => {
    if (!visible) return;
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [updatePosition, visible]);

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        className="risk-metric-help"
        aria-label={`Explain ${label}`}
        aria-describedby={tooltipId}
        onBlur={() => setVisible(false)}
        onFocus={showTooltip}
        onKeyDown={(event) => event.key === "Escape" && setVisible(false)}
        onMouseEnter={showTooltip}
        onMouseLeave={() => setVisible(false)}
      >
        <span>{label}</span>
        <CircleHelp size={12} aria-hidden="true" />
      </button>
      {createPortal(
        <span
          id={tooltipId}
          className={`risk-metric-tooltip risk-metric-tooltip--${position.side}${visible ? " is-visible" : ""}`}
          role="tooltip"
          style={{ left: position.left, top: position.top, width: position.width }}
        >
          {text}
        </span>,
        document.body,
      )}
    </>
  );
}

import { CircleHelp } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { createPortal } from "react-dom";

interface HelpTooltipProps {
  className?: string;
  label: string;
  text: string;
}

interface TooltipPosition {
  left: number;
  side: "bottom" | "right" | "top";
  top: number;
  width: number;
}

export function HelpTooltip({ className = "", label, text }: HelpTooltipProps) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [visible, setVisible] = useState(false);
  const [position, setPosition] = useState<TooltipPosition>({
    left: 0,
    side: "right",
    top: 0,
    width: 360,
  });

  const updatePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;

    const rect = trigger.getBoundingClientRect();
    const viewportPadding = 16;
    const gap = 12;
    const maxWidth = Math.min(360, window.innerWidth - viewportPadding * 2);
    const availableRight = window.innerWidth - rect.right - gap - viewportPadding;

    if (availableRight >= 280) {
      setPosition({
        left: rect.right + gap,
        side: "right",
        top: Math.min(Math.max(rect.top - 12, viewportPadding), window.innerHeight - 220),
        width: Math.min(maxWidth, availableRight),
      });
      return;
    }

    const side = rect.top > window.innerHeight / 2 ? "top" : "bottom";
    setPosition({
      left: Math.min(
        Math.max(rect.right - maxWidth, viewportPadding),
        window.innerWidth - maxWidth - viewportPadding,
      ),
      side,
      top: side === "top" ? rect.top - gap : rect.bottom + gap,
      width: maxWidth,
    });
  }, []);

  const showTooltip = useCallback(() => {
    updatePosition();
    setVisible(true);
  }, [updatePosition]);

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    setVisible(false);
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
    <span className={`evidence-help ${className}`.trim()}>
      <button
        ref={triggerRef}
        type="button"
        className="evidence-help__trigger"
        aria-label={label}
        aria-describedby={tooltipId}
        onBlur={() => setVisible(false)}
        onClick={showTooltip}
        onFocus={showTooltip}
        onKeyDown={handleKeyDown}
        onMouseEnter={showTooltip}
        onMouseLeave={() => setVisible(false)}
      >
        <CircleHelp size={16} aria-hidden="true" />
      </button>
      {createPortal(
        <span
          id={tooltipId}
          className={`evidence-help__tooltip evidence-help__tooltip--${position.side}${visible ? " is-visible" : ""}`}
          role="tooltip"
          style={{ left: position.left, top: position.top, width: position.width }}
        >
          {text}
        </span>,
        document.body,
      )}
    </span>
  );
}

import {
  forwardRef,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import type {
  ComponentPropsWithoutRef,
  KeyboardEvent as ReactKeyboardEvent,
  PointerEvent as ReactPointerEvent,
  UIEvent as ReactUIEvent,
} from "react";

type ScrollAxis = "horizontal" | "vertical";

interface ScrollMetrics {
  clientHeight: number;
  clientWidth: number;
  horizontalTrackSize: number;
  scrollHeight: number;
  scrollLeft: number;
  scrollTop: number;
  scrollWidth: number;
  verticalTrackSize: number;
}

interface DragState {
  axis: ScrollAxis;
  pointerId: number;
  scrollRange: number;
  startPointer: number;
  startScroll: number;
  thumbTravel: number;
}

interface ThumbGeometry {
  offset: number;
  scrollRange: number;
  size: number;
  travel: number;
}

interface MatrixScrollAreaProps extends ComponentPropsWithoutRef<"div"> {
  shellClassName?: string;
  scrollbarLabel: string;
}

const EMPTY_METRICS: ScrollMetrics = {
  clientHeight: 0,
  clientWidth: 0,
  horizontalTrackSize: 0,
  scrollHeight: 0,
  scrollLeft: 0,
  scrollTop: 0,
  scrollWidth: 0,
  verticalTrackSize: 0,
};

const MINIMUM_THUMB_SIZE = 64;

export const MatrixScrollArea = forwardRef<HTMLDivElement, MatrixScrollAreaProps>(
  function MatrixScrollArea(
    {
      children,
      className,
      id,
      onScroll,
      shellClassName,
      scrollbarLabel,
      ...viewportProps
    },
    forwardedRef,
  ) {
    const generatedId = useId();
    const viewportId = id ?? `matrix-scroll-${generatedId}`;
    const viewportRef = useRef<HTMLDivElement>(null);
    const horizontalTrackRef = useRef<HTMLDivElement>(null);
    const verticalTrackRef = useRef<HTMLDivElement>(null);
    const dragRef = useRef<DragState | null>(null);
    const [draggingAxis, setDraggingAxis] = useState<ScrollAxis | null>(null);
    const [metrics, setMetrics] = useState<ScrollMetrics>(EMPTY_METRICS);

    const assignViewportRef = useCallback((node: HTMLDivElement | null) => {
      viewportRef.current = node;
      if (typeof forwardedRef === "function") forwardedRef(node);
      else if (forwardedRef) forwardedRef.current = node;
    }, [forwardedRef]);

    const updateMetrics = useCallback(() => {
      const viewport = viewportRef.current;
      if (!viewport) return;
      const next: ScrollMetrics = {
        clientHeight: viewport.clientHeight,
        clientWidth: viewport.clientWidth,
        horizontalTrackSize: horizontalTrackRef.current?.clientWidth ?? 0,
        scrollHeight: viewport.scrollHeight,
        scrollLeft: viewport.scrollLeft,
        scrollTop: viewport.scrollTop,
        scrollWidth: viewport.scrollWidth,
        verticalTrackSize: verticalTrackRef.current?.clientHeight ?? 0,
      };
      setMetrics((current) => metricsEqual(current, next) ? current : next);
    }, []);

    useLayoutEffect(() => {
      updateMetrics();
    });

    useEffect(() => {
      const viewport = viewportRef.current;
      if (!viewport) return;
      const observer = typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(updateMetrics);
      observer?.observe(viewport);
      if (viewport.firstElementChild instanceof HTMLElement) {
        observer?.observe(viewport.firstElementChild);
      }
      if (horizontalTrackRef.current) observer?.observe(horizontalTrackRef.current);
      if (verticalTrackRef.current) observer?.observe(verticalTrackRef.current);
      window.addEventListener("resize", updateMetrics);
      return () => {
        observer?.disconnect();
        window.removeEventListener("resize", updateMetrics);
      };
    }, [updateMetrics]);

    const horizontal = thumbGeometry(
      metrics.horizontalTrackSize,
      metrics.clientWidth,
      metrics.scrollWidth,
      metrics.scrollLeft,
    );
    const vertical = thumbGeometry(
      metrics.verticalTrackSize,
      metrics.clientHeight,
      metrics.scrollHeight,
      metrics.scrollTop,
    );

    function setScroll(axis: ScrollAxis, value: number) {
      const viewport = viewportRef.current;
      if (!viewport) return;
      if (axis === "horizontal") viewport.scrollLeft = value;
      else viewport.scrollTop = value;
      if (typeof window.requestAnimationFrame === "function") {
        window.requestAnimationFrame(updateMetrics);
      } else {
        updateMetrics();
      }
    }

    function handleScroll(event: ReactUIEvent<HTMLDivElement>) {
      updateMetrics();
      onScroll?.(event);
    }

    function handleTrackPointerDown(
      axis: ScrollAxis,
      event: ReactPointerEvent<HTMLDivElement>,
    ) {
      if (event.target !== event.currentTarget) return;
      const geometry = axis === "horizontal" ? horizontal : vertical;
      if (geometry.scrollRange <= 0 || geometry.travel <= 0) return;
      const rect = event.currentTarget.getBoundingClientRect();
      const pointer = axis === "horizontal" ? event.clientX - rect.left : event.clientY - rect.top;
      const ratio = clamp((pointer - geometry.size / 2) / geometry.travel, 0, 1);
      setScroll(axis, ratio * geometry.scrollRange);
    }

    function handleThumbPointerDown(
      axis: ScrollAxis,
      event: ReactPointerEvent<HTMLDivElement>,
    ) {
      const geometry = axis === "horizontal" ? horizontal : vertical;
      if (geometry.scrollRange <= 0 || geometry.travel <= 0) return;
      event.preventDefault();
      event.stopPropagation();
      event.currentTarget.setPointerCapture?.(event.pointerId);
      dragRef.current = {
        axis,
        pointerId: event.pointerId,
        scrollRange: geometry.scrollRange,
        startPointer: axis === "horizontal" ? event.clientX : event.clientY,
        startScroll: axis === "horizontal" ? metrics.scrollLeft : metrics.scrollTop,
        thumbTravel: geometry.travel,
      };
      setDraggingAxis(axis);
    }

    function handleThumbPointerMove(event: ReactPointerEvent<HTMLDivElement>) {
      const drag = dragRef.current;
      if (!drag || drag.pointerId !== event.pointerId || drag.thumbTravel <= 0) return;
      const pointer = drag.axis === "horizontal" ? event.clientX : event.clientY;
      const scrollDelta = ((pointer - drag.startPointer) / drag.thumbTravel) * drag.scrollRange;
      setScroll(drag.axis, clamp(drag.startScroll + scrollDelta, 0, drag.scrollRange));
    }

    function endThumbDrag(event: ReactPointerEvent<HTMLDivElement>) {
      if (dragRef.current?.pointerId !== event.pointerId) return;
      event.currentTarget.releasePointerCapture?.(event.pointerId);
      dragRef.current = null;
      setDraggingAxis(null);
    }

    function handleScrollbarKeyDown(
      axis: ScrollAxis,
      event: ReactKeyboardEvent<HTMLDivElement>,
    ) {
      const geometry = axis === "horizontal" ? horizontal : vertical;
      const current = axis === "horizontal" ? metrics.scrollLeft : metrics.scrollTop;
      const pageSize = axis === "horizontal" ? metrics.clientWidth : metrics.clientHeight;
      let next = current;
      if (event.key === "Home") next = 0;
      else if (event.key === "End") next = geometry.scrollRange;
      else if (event.key === "PageUp") next -= pageSize * 0.9;
      else if (event.key === "PageDown") next += pageSize * 0.9;
      else if (axis === "horizontal" && event.key === "ArrowLeft") next -= 48;
      else if (axis === "horizontal" && event.key === "ArrowRight") next += 48;
      else if (axis === "vertical" && event.key === "ArrowUp") next -= 48;
      else if (axis === "vertical" && event.key === "ArrowDown") next += 48;
      else return;
      event.preventDefault();
      setScroll(axis, clamp(next, 0, geometry.scrollRange));
    }

    return (
      <div className={["matrix-scroll-area", shellClassName].filter(Boolean).join(" ")}>
        <div
          {...viewportProps}
          ref={assignViewportRef}
          id={viewportId}
          className={["matrix-scroll-area__viewport", className].filter(Boolean).join(" ")}
          onScroll={handleScroll}
        >
          {children}
        </div>
        <div
          ref={horizontalTrackRef}
          className={`matrix-scrollbar matrix-scrollbar--horizontal${horizontal.scrollRange > 0 ? "" : " matrix-scrollbar--disabled"}`}
          role="scrollbar"
          aria-label={`${scrollbarLabel} horizontal scrollbar`}
          aria-controls={viewportId}
          aria-orientation="horizontal"
          aria-valuemin={0}
          aria-valuemax={Math.round(horizontal.scrollRange)}
          aria-valuenow={Math.round(metrics.scrollLeft)}
          tabIndex={horizontal.scrollRange > 0 ? 0 : -1}
          onKeyDown={(event) => handleScrollbarKeyDown("horizontal", event)}
          onPointerDown={(event) => handleTrackPointerDown("horizontal", event)}
        >
          <div
            className={`matrix-scrollbar__thumb${draggingAxis === "horizontal" ? " matrix-scrollbar__thumb--dragging" : ""}`}
            style={{ width: horizontal.size, transform: `translateX(${horizontal.offset}px)` }}
            onPointerDown={(event) => handleThumbPointerDown("horizontal", event)}
            onPointerMove={handleThumbPointerMove}
            onPointerUp={endThumbDrag}
            onPointerCancel={endThumbDrag}
          />
        </div>
        <div
          ref={verticalTrackRef}
          className={`matrix-scrollbar matrix-scrollbar--vertical${vertical.scrollRange > 0 ? "" : " matrix-scrollbar--disabled"}`}
          role="scrollbar"
          aria-label={`${scrollbarLabel} vertical scrollbar`}
          aria-controls={viewportId}
          aria-orientation="vertical"
          aria-valuemin={0}
          aria-valuemax={Math.round(vertical.scrollRange)}
          aria-valuenow={Math.round(metrics.scrollTop)}
          tabIndex={vertical.scrollRange > 0 ? 0 : -1}
          onKeyDown={(event) => handleScrollbarKeyDown("vertical", event)}
          onPointerDown={(event) => handleTrackPointerDown("vertical", event)}
        >
          <div
            className={`matrix-scrollbar__thumb${draggingAxis === "vertical" ? " matrix-scrollbar__thumb--dragging" : ""}`}
            style={{ height: vertical.size, transform: `translateY(${vertical.offset}px)` }}
            onPointerDown={(event) => handleThumbPointerDown("vertical", event)}
            onPointerMove={handleThumbPointerMove}
            onPointerUp={endThumbDrag}
            onPointerCancel={endThumbDrag}
          />
        </div>
        <div className="matrix-scrollbar-corner" aria-hidden="true" />
      </div>
    );
  },
);

function thumbGeometry(
  trackSize: number,
  clientSize: number,
  scrollSize: number,
  scrollPosition: number,
): ThumbGeometry {
  const scrollRange = Math.max(scrollSize - clientSize, 0);
  if (trackSize <= 0) return { offset: 0, scrollRange, size: 0, travel: 0 };
  const proportionalSize = scrollSize > 0 ? trackSize * (clientSize / scrollSize) : trackSize;
  const size = scrollRange > 0
    ? clamp(proportionalSize, Math.min(MINIMUM_THUMB_SIZE, trackSize), trackSize)
    : trackSize;
  const travel = Math.max(trackSize - size, 0);
  const offset = scrollRange > 0 ? (clamp(scrollPosition, 0, scrollRange) / scrollRange) * travel : 0;
  return { offset, scrollRange, size, travel };
}

function metricsEqual(left: ScrollMetrics, right: ScrollMetrics): boolean {
  return Object.keys(left).every((key) => (
    left[key as keyof ScrollMetrics] === right[key as keyof ScrollMetrics]
  ));
}

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(Math.max(value, minimum), maximum);
}

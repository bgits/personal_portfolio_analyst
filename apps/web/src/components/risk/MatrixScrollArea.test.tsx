import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { MatrixScrollArea } from "./MatrixScrollArea";

const originalPointerEvent = window.PointerEvent;

afterEach(() => {
  cleanup();
  Object.defineProperty(window, "PointerEvent", {
    configurable: true,
    value: originalPointerEvent,
  });
});

test("keeps keyboard and track controls synchronized with the matrix viewport", async () => {
  Object.defineProperty(window, "PointerEvent", {
    configurable: true,
    value: MouseEvent,
  });
  render(
    <MatrixScrollArea scrollbarLabel="Test matrix" data-testid="matrix-viewport">
      <div>Matrix content</div>
    </MatrixScrollArea>,
  );

  const viewport = screen.getByTestId("matrix-viewport");
  const horizontal = screen.getByRole("scrollbar", { name: "Test matrix horizontal scrollbar" });
  const vertical = screen.getByRole("scrollbar", { name: "Test matrix vertical scrollbar" });

  Object.defineProperties(viewport, {
    clientHeight: { configurable: true, value: 100 },
    clientWidth: { configurable: true, value: 100 },
    scrollHeight: { configurable: true, value: 400 },
    scrollLeft: { configurable: true, value: 0, writable: true },
    scrollTop: { configurable: true, value: 0, writable: true },
    scrollWidth: { configurable: true, value: 500 },
  });
  Object.defineProperty(horizontal, "clientWidth", { configurable: true, value: 100 });
  Object.defineProperty(vertical, "clientHeight", { configurable: true, value: 100 });
  Object.defineProperty(horizontal, "getBoundingClientRect", {
    configurable: true,
    value: () => ({
      bottom: 28,
      height: 28,
      left: 0,
      right: 100,
      top: 0,
      width: 100,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    }),
  });

  fireEvent(window, new Event("resize"));
  await waitFor(() => expect(horizontal).toHaveAttribute("aria-valuemax", "400"));

  fireEvent.keyDown(horizontal, { key: "End" });
  expect(viewport.scrollLeft).toBe(400);
  fireEvent.keyDown(vertical, { key: "End" });
  expect(viewport.scrollTop).toBe(300);

  viewport.scrollLeft = 0;
  fireEvent.scroll(viewport);
  await waitFor(() => expect(horizontal).toHaveAttribute("aria-valuenow", "0"));
  fireEvent.pointerDown(horizontal, { clientX: 80, clientY: 14, pointerId: 1 });
  expect(viewport.scrollLeft).toBe(400);
});

export type MetricPlacement = "before" | "after";

export interface PointerPosition {
  x: number;
  y: number;
}

export interface TargetBounds {
  left: number;
  top: number;
  width: number;
  height: number;
}

export function dropDestinationIndex(
  sourceIndex: number,
  targetIndex: number,
  placement: MetricPlacement,
): number {
  let destinationIndex = targetIndex;
  if (sourceIndex < targetIndex) destinationIndex -= 1;
  if (placement === "after") destinationIndex += 1;
  return destinationIndex;
}

export function pointerPlacement(
  pointer: PointerPosition,
  target: TargetBounds,
): MetricPlacement {
  const centerX = target.left + target.width / 2;
  const centerY = target.top + target.height / 2;
  const useVerticalPosition = Math.abs(pointer.y - centerY) > target.height / 4;
  const placeAfter = useVerticalPosition ? pointer.y > centerY : pointer.x > centerX;
  return placeAfter ? "after" : "before";
}

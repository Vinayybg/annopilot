import type { Box } from "../api/types";

export interface View {
  scale: number;
  x: number;
  y: number;
}

export interface Point {
  x: number;
  y: number;
}

export const MIN_SCALE = 0.02;
export const MAX_SCALE = 40;

/** Scale and offset that centre the whole image in the stage. */
export function fitView(stageW: number, stageH: number, imgW: number, imgH: number, pad = 16): View {
  const scale = Math.min((stageW - 2 * pad) / imgW, (stageH - 2 * pad) / imgH);
  const s = Math.min(Math.max(scale, MIN_SCALE), MAX_SCALE);
  return { scale: s, x: (stageW - imgW * s) / 2, y: (stageH - imgH * s) / 2 };
}

/** Zoom by `factor` while keeping the image point under `pointer` fixed on screen. */
export function zoomAt(view: View, pointer: Point, factor: number): View {
  const scale = Math.min(Math.max(view.scale * factor, MIN_SCALE), MAX_SCALE);
  const ix = (pointer.x - view.x) / view.scale;
  const iy = (pointer.y - view.y) / view.scale;
  return { scale, x: pointer.x - ix * scale, y: pointer.y - iy * scale };
}

/** Box spanned by two corner points, in any drag direction. */
export function boxFromPoints(a: Point, b: Point): Box {
  return {
    x: Math.min(a.x, b.x),
    y: Math.min(a.y, b.y),
    w: Math.abs(a.x - b.x),
    h: Math.abs(a.y - b.y),
  };
}

/** Clip a box to the image; null when less than `minSize` pixels remain. */
export function clampBox(box: Box, imgW: number, imgH: number, minSize = 1): Box | null {
  const x1 = Math.min(Math.max(box.x, 0), imgW);
  const y1 = Math.min(Math.max(box.y, 0), imgH);
  const x2 = Math.min(Math.max(box.x + box.w, 0), imgW);
  const y2 = Math.min(Math.max(box.y + box.h, 0), imgH);
  if (x2 - x1 < minSize || y2 - y1 < minSize) return null;
  return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
}

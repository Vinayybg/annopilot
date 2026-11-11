import { describe, expect, it } from "vitest";
import { boxFromPoints, clampBox, fitView, zoomAt } from "./geometry";

describe("fitView", () => {
  it("centres a wide image and keeps it inside the stage", () => {
    const v = fitView(1000, 800, 2000, 1000, 0);
    expect(v.scale).toBe(0.5);
    expect(v.x).toBe(0);
    expect(v.y).toBe(150);
  });
});

describe("zoomAt", () => {
  it("keeps the image point under the pointer fixed", () => {
    const v = { scale: 1, x: 100, y: 50 };
    const pointer = { x: 300, y: 250 };
    const before = { x: (pointer.x - v.x) / v.scale, y: (pointer.y - v.y) / v.scale };
    const z = zoomAt(v, pointer, 2);
    const after = { x: (pointer.x - z.x) / z.scale, y: (pointer.y - z.y) / z.scale };
    expect(z.scale).toBe(2);
    expect(after.x).toBeCloseTo(before.x);
    expect(after.y).toBeCloseTo(before.y);
  });
  it("limits the zoom range", () => {
    expect(zoomAt({ scale: 39, x: 0, y: 0 }, { x: 0, y: 0 }, 10).scale).toBe(40);
  });
});

describe("boxFromPoints", () => {
  it("works for any drag direction", () => {
    expect(boxFromPoints({ x: 50, y: 40 }, { x: 10, y: 10 })).toEqual({ x: 10, y: 10, w: 40, h: 30 });
  });
});

describe("clampBox", () => {
  it("clips to the image", () => {
    expect(clampBox({ x: -10, y: 80, w: 100, h: 100 }, 200, 100)).toEqual({ x: 0, y: 80, w: 90, h: 20 });
  });
  it("rejects boxes that vanish", () => {
    expect(clampBox({ x: 300, y: 10, w: 20, h: 20 }, 200, 100)).toBeNull();
  });
});

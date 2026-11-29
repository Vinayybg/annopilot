import { describe, expect, it } from "vitest";
import type { Annotation } from "../api/types";
import { clampScore, confident, isShown, nextToReview, reviewOrder } from "./review";

function ann(id: number, status: Annotation["status"], score: number | null): Annotation {
  return {
    id,
    image_id: 1,
    class_id: 1,
    bbox: { x: 0, y: 0, w: 10, h: 10 },
    polygon: null,
    source: score === null ? "manual" : "model",
    status,
    score,
    model_name: null,
    created_at: "",
    updated_at: "",
  };
}

describe("review helpers", () => {
  it("hides rejected boxes and suggestions below the minimum score", () => {
    expect(isShown(ann(1, "rejected", 0.9), 0.3)).toBe(false);
    expect(isShown(ann(2, "proposed", 0.2), 0.3)).toBe(false);
    expect(isShown(ann(3, "proposed", 0.3), 0.3)).toBe(true);
  });

  it("never hides boxes that a person drew or accepted", () => {
    expect(isShown(ann(4, "accepted", 0.05), 0.5)).toBe(true);
    expect(isShown(ann(5, "accepted", null), 0.5)).toBe(true);
  });

  it("orders waiting suggestions by score, best first", () => {
    const list = [ann(1, "proposed", 0.4), ann(2, "proposed", 0.9), ann(3, "accepted", 0.99), ann(4, "proposed", 0.1)];
    expect(reviewOrder(list, 0.3).map((a) => a.id)).toEqual([2, 1]);
  });

  it("finds the next suggestion and skips the excluded one", () => {
    const list = [ann(1, "proposed", 0.4), ann(2, "proposed", 0.9)];
    expect(nextToReview(list, 0.3)).toBe(2);
    expect(nextToReview(list, 0.3, 2)).toBe(1);
    expect(nextToReview([ann(3, "accepted", 0.9)], 0.3)).toBeNull();
  });

  it("keeps the score in a sensible range", () => {
    expect(clampScore(-1)).toBe(0);
    expect(clampScore(5)).toBe(0.9);
  });

  it("confident returns only shown suggestions at or above the cutoff", () => {
    const list = [ann(1, "proposed", 0.9), ann(2, "proposed", 0.7), ann(3, "proposed", 0.5), ann(4, "accepted", 0.95), ann(5, "proposed", 0.2)];
    expect(confident(list, 0.3, 0.7).map((a) => a.id)).toEqual([1, 2]);
    expect(confident(list, 0.8, 0.7).map((a) => a.id)).toEqual([1]);
  });
});

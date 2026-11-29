import type { Annotation } from "../api/types";

const KEY = "annopilot.minScore";
export const DEFAULT_MIN_SCORE = 0.3;

export function clampScore(v: number): number {
  return Math.min(0.9, Math.max(0, v));
}

export function loadMinScore(): number {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw === null) return DEFAULT_MIN_SCORE;
    const v = Number(raw);
    return Number.isFinite(v) ? clampScore(v) : DEFAULT_MIN_SCORE;
  } catch {
    return DEFAULT_MIN_SCORE;
  }
}

export function saveMinScore(v: number): void {
  try {
    localStorage.setItem(KEY, String(v));
  } catch {
    /* storage can be unavailable; the setting then only lasts for this page */
  }
}

/** A box is drawn unless it was rejected or is a suggestion scoring below the chosen minimum. */
export function isShown(a: Annotation, minScore: number): boolean {
  if (a.status === "rejected") return false;
  if (a.status === "proposed" && a.score !== null && a.score < minScore) return false;
  return true;
}

/** Shown suggestions waiting for a decision, best score first. */
export function reviewOrder(list: Annotation[], minScore: number): Annotation[] {
  return list
    .filter((a) => a.status === "proposed" && isShown(a, minScore))
    .sort((x, y) => (y.score ?? 0) - (x.score ?? 0));
}

/** The next suggestion to look at (best score first), or null when none is left. */
export function nextToReview(list: Annotation[], minScore: number, excludeId: number | null = null): number | null {
  const next = reviewOrder(list, minScore).find((a) => a.id !== excludeId);
  return next ? next.id : null;
}

/** Shown suggestions the model is sure about: score at or above the cutoff. */
export function confident(list: Annotation[], minScore: number, cutoff: number): Annotation[] {
  return reviewOrder(list, minScore).filter((a) => (a.score ?? 0) >= cutoff);
}

export const CONFIDENT_CUTOFF = 0.7;

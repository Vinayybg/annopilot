import type { ModelInfo, Project } from "../api/types";

export interface ModelRow {
  id: string;
  name: string;
  route: string;
  ready: boolean;
}

const ROUTE: Record<string, string> = {
  specialist: "Trained specialist",
  generalist: "COCO generalist",
  "open-vocab": "Any label you type",
};

/** The newest projects first, at most `n`. */
export function recentProjects(projects: Project[], n = 3): Project[] {
  return [...projects].sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, n);
}

/** One row per model the service offers, plus Click to box, which loads on first use. */
export function modelRows(info: ModelInfo | null): ModelRow[] {
  if (info === null) return [];
  const rows: ModelRow[] = info.models.map((m) => ({
    id: m.id,
    name: m.name,
    route: ROUTE[m.id] ?? m.id,
    ready: m.id === "specialist" ? info.loaded : true,
  }));
  rows.push({ id: "click-to-box", name: "Segment Anything (base)", route: "Click to box", ready: true });
  return rows;
}

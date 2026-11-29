import { describe, expect, it } from "vitest";
import type { ModelInfo, Project } from "../api/types";
import { modelRows, recentProjects } from "./landing";

const project = (id: number, created_at: string): Project => ({ id, name: `p${id}`, description: "", created_at, classes: [] });

describe("recentProjects", () => {
  it("puts the newest first and caps the list", () => {
    const list = [project(1, "2026-11-01T00:00:00Z"), project(2, "2026-11-20T00:00:00Z"), project(3, "2026-11-10T00:00:00Z"), project(4, "2026-11-05T00:00:00Z")];
    expect(recentProjects(list, 3).map((p) => p.id)).toEqual([2, 3, 4]);
  });
  it("does not change the list it was given", () => {
    const list = [project(1, "2026-11-01T00:00:00Z"), project(2, "2026-11-20T00:00:00Z")];
    recentProjects(list);
    expect(list.map((p) => p.id)).toEqual([1, 2]);
  });
});

describe("modelRows", () => {
  const info: ModelInfo = {
    loaded: false,
    model_name: null,
    class_names: [],
    models: [
      { id: "specialist", name: "rf-detr-large", open_vocab: false },
      { id: "open-vocab", name: "owlv2", open_vocab: true },
    ],
  };
  it("is empty while the model service has not answered", () => {
    expect(modelRows(null)).toEqual([]);
  });
  it("marks the specialist as not ready when its weights are missing", () => {
    const rows = modelRows(info);
    expect(rows.find((r) => r.id === "specialist")?.ready).toBe(false);
    expect(rows.find((r) => r.id === "open-vocab")?.ready).toBe(true);
  });
  it("always lists Click to box last", () => {
    const rows = modelRows(info);
    expect(rows[rows.length - 1].route).toBe("Click to box");
  });
});

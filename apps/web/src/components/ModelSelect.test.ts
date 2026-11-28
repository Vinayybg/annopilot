import { beforeEach, describe, expect, it, vi } from "vitest";
import { loadChoice, optionLabel, saveChoice } from "./ModelSelect";

// The tests run in Node, so give the code a tiny in-memory localStorage.
function fakeWindow() {
  const store = new Map<string, string>();
  vi.stubGlobal("window", {
    localStorage: {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    },
  });
}

describe("model choice", () => {
  beforeEach(fakeWindow);

  it("defaults to auto", () => {
    expect(loadChoice()).toBe("auto");
  });

  it("remembers the last choice", () => {
    saveChoice("open-vocab");
    expect(loadChoice()).toBe("open-vocab");
  });

  it("ignores a stored value it does not know", () => {
    window.localStorage.setItem("annopilot.model", "something-else");
    expect(loadChoice()).toBe("auto");
  });

  it("labels the two kinds of model for the user", () => {
    expect(optionLabel("open-vocab", "owlv2")).toContain("Any labels");
    expect(optionLabel("generalist", "rf-detr-medium")).toContain("fast");
    expect(optionLabel("specialist", "rf-detr")).toContain("specialist");
  });
});

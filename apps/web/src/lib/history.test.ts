import { describe, expect, it } from "vitest";
import { History } from "./history";

function counter() {
  const log: string[] = [];
  const entry = (label: string) => ({
    label,
    undo: async () => void log.push(`undo ${label}`),
    redo: async () => void log.push(`redo ${label}`),
  });
  return { log, entry };
}

describe("History", () => {
  it("undoes in reverse order and redoes in order", async () => {
    const { log, entry } = counter();
    const h = new History();
    h.push(entry("a"));
    h.push(entry("b"));
    expect(await h.undo()).toBe("b");
    expect(await h.undo()).toBe("a");
    expect(await h.undo()).toBeNull();
    expect(await h.redo()).toBe("a");
    expect(await h.redo()).toBe("b");
    expect(await h.redo()).toBeNull();
    expect(log).toEqual(["undo b", "undo a", "redo a", "redo b"]);
  });

  it("a new action clears the redo chain", async () => {
    const { entry } = counter();
    const h = new History();
    h.push(entry("a"));
    await h.undo();
    expect(h.canRedo).toBe(true);
    h.push(entry("b"));
    expect(h.canRedo).toBe(false);
    expect(h.nextUndo).toBe("b");
  });

  it("keeps an entry when undo fails, so it can be retried", async () => {
    const h = new History();
    let fail = true;
    h.push({
      label: "x",
      undo: async () => {
        if (fail) throw new Error("offline");
      },
      redo: async () => {},
    });
    await expect(h.undo()).rejects.toThrow("offline");
    expect(h.canUndo).toBe(true);
    expect(h.canRedo).toBe(false);
    fail = false;
    expect(await h.undo()).toBe("x");
  });

  it("drops the oldest entries past the limit", async () => {
    const { entry } = counter();
    const h = new History(2);
    h.push(entry("a"));
    h.push(entry("b"));
    h.push(entry("c"));
    expect(await h.undo()).toBe("c");
    expect(await h.undo()).toBe("b");
    expect(await h.undo()).toBeNull();
  });

  it("clear empties both stacks", async () => {
    const { entry } = counter();
    const h = new History();
    h.push(entry("a"));
    await h.undo();
    h.clear();
    expect(h.canUndo || h.canRedo).toBe(false);
  });
});

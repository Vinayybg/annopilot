/** Undo and redo for editor actions. Each entry knows how to reverse and repeat itself. */
export interface Entry {
  label: string;
  undo: () => Promise<void>;
  redo: () => Promise<void>;
}

export class History {
  private past: Entry[] = [];
  private future: Entry[] = [];

  constructor(private readonly limit = 100) {}

  get canUndo(): boolean {
    return this.past.length > 0;
  }
  get canRedo(): boolean {
    return this.future.length > 0;
  }
  get nextUndo(): string | null {
    return this.past[this.past.length - 1]?.label ?? null;
  }
  get nextRedo(): string | null {
    return this.future[this.future.length - 1]?.label ?? null;
  }

  /** A new action ends the redo chain, as in any editor. */
  push(entry: Entry): void {
    this.past.push(entry);
    if (this.past.length > this.limit) this.past.shift();
    this.future = [];
  }

  /** Returns the label of what was undone, or null when there is nothing to undo.
   *  If the entry fails it stays on the stack so the person can try again. */
  async undo(): Promise<string | null> {
    const e = this.past[this.past.length - 1];
    if (!e) return null;
    await e.undo();
    this.past.pop();
    this.future.push(e);
    return e.label;
  }

  async redo(): Promise<string | null> {
    const e = this.future[this.future.length - 1];
    if (!e) return null;
    await e.redo();
    this.future.pop();
    this.past.push(e);
    return e.label;
  }

  clear(): void {
    this.past = [];
    this.future = [];
  }
}

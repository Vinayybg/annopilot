import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { ModelInfo } from "../api/types";

export type ModelChoice = "auto" | "specialist" | "generalist" | "open-vocab";

const KEY = "annopilot.model";

export function loadChoice(): ModelChoice {
  try {
    const v = window.localStorage.getItem(KEY);
    if (v === "auto" || v === "specialist" || v === "generalist" || v === "open-vocab") return v;
  } catch {
    /* storage can be unavailable; the default is fine */
  }
  return "auto";
}

export function saveChoice(v: ModelChoice) {
  try {
    window.localStorage.setItem(KEY, v);
  } catch {
    /* ignore */
  }
}

export function optionLabel(id: string, name: string): string {
  if (id === "open-vocab") return `Any labels, slower (open-vocabulary, ${name})`;
  if (id === "generalist") return `Everyday objects, fast (${name})`;
  return `Trained specialist (${name})`;
}

/** Lets the user choose which detector makes suggestions. "Auto" picks the specialist only
 *  when it knows every label of the project, otherwise the open-vocabulary model. */
export default function ModelSelect({
  value,
  onChange,
  disabled,
}: {
  value: ModelChoice;
  onChange: (v: ModelChoice) => void;
  disabled?: boolean;
}) {
  const [info, setInfo] = useState<ModelInfo | null>(null);

  useEffect(() => {
    api
      .modelInfo()
      .then(setInfo)
      .catch(() => setInfo(null));
  }, []);

  const models = info?.models ?? [];
  if (models.length < 2) return null; // nothing to choose between

  return (
    <label title="Which model makes the suggestions">
      Model{" "}
      <select
        value={value}
        disabled={disabled}
        onChange={(e) => {
          const v = e.target.value as ModelChoice;
          saveChoice(v);
          onChange(v);
        }}
      >
        <option value="auto">Auto (by your labels)</option>
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {optionLabel(m.id, m.name)}
          </option>
        ))}
      </select>
    </label>
  );
}

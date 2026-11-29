import { useEffect, useState } from "react";
import { api } from "../api/client";
import Frame from "./Frame";
import CountUp from "./CountUp";
import type { EffortSummary } from "../api/types";

const LABELS: [keyof EffortSummary["counts"], string][] = [
  ["drawn", "Drawn by hand"],
  ["confirmed", "Suggestion confirmed"],
  ["corrected", "Suggestion corrected"],
  ["rejected", "Suggestion rejected (no box)"],
  ["auto", "Auto-accepted"],
];

const fmt = (s: number) => (s >= 90 ? `${(s / 60).toFixed(1)} min` : `${Math.round(s)} s`);

export default function EffortPanel({ projectId }: { projectId: number }) {
  const [e, setE] = useState<EffortSummary | null>(null);

  useEffect(() => {
    api.effort(projectId).then(setE).catch(() => setE(null));
  }, [projectId]);

  if (!e || e.boxes === 0) return null;
  const assumed = Object.values(e.seconds_per_box).some((v) => v.basis === "assumed");

  const share = e.saved_share !== null ? Math.round(e.saved_share * 100) : null;

  return (
    <Frame>
      <h3>Effort saved per box (estimate)</h3>
      <div className="stat" style={{ padding: "0.4rem 0" }}>
        <b className="lens" style={{ color: "var(--lens)" }}>
          {share !== null ? <CountUp value={share} suffix="%" /> : "–"}
        </b>
        <span>
          less effort per box than drawing all {e.boxes} boxes by hand ({fmt(e.assisted_seconds)} instead of {fmt(e.manual_seconds)})
        </span>
      </div>
      <div className="meter" style={{ margin: "0.5rem 0 0.8rem" }}>
        <i style={{ width: `${share ?? 0}%` }} />
      </div>
      <table>
        <thead>
          <tr>
            <th align="left">How the box got here</th>
            <th align="right">Boxes</th>
            <th align="right">Per box</th>
          </tr>
        </thead>
        <tbody>
          {LABELS.map(([k, label]) => (
            <tr key={k}>
              <td>{label}</td>
              <td align="right">{e.counts[k]}</td>
              <td align="right">
                {e.seconds_per_box[k].value}s <span className="muted">{e.seconds_per_box[k].basis}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        This counts the work on each box only. It leaves out waiting for the model and deciding which suggestions to
        trust. In our user study (4 people, 40 images per condition), assisted labeling took longer per image than
        manual labeling (51.5 s against 24.1 s), so treat this number as an estimate, not a measured time saving.
      </p>
      {assumed && (
        <p className="muted">"Assumed" times are placeholders until enough of your own actions are logged.</p>
      )}
    </Frame>
  );
}

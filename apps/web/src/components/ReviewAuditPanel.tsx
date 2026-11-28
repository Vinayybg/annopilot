import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import Frame from "./Frame";
import type { Annotation, AuditSummary, LabelClass, ReviewItem } from "../api/types";

function Crop({ ann, className }: { ann: Annotation; className: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const img = new Image();
    img.onload = () => {
      const c = ref.current;
      if (!c) return;
      const { x, y, w, h } = ann.bbox;
      const pad = Math.max(w, h) * 0.5 + 20;
      const sx = Math.max(0, x - pad);
      const sy = Math.max(0, y - pad);
      const sw = Math.min(img.width - sx, w + 2 * pad);
      const sh = Math.min(img.height - sy, h + 2 * pad);
      const scale = Math.min(480 / sw, 360 / sh);
      c.width = sw * scale;
      c.height = sh * scale;
      const g = c.getContext("2d");
      if (!g) return;
      g.drawImage(img, sx, sy, sw, sh, 0, 0, c.width, c.height);
      g.strokeStyle = "#3dd6d0";
      g.lineWidth = 3;
      g.strokeRect((x - sx) * scale, (y - sy) * scale, w * scale, h * scale);
    };
    img.src = api.imageUrl(ann.image_id);
  }, [ann]);
  return <canvas ref={ref} className={className} />;
}

export default function ReviewAuditPanel({ projectId, classes }: { projectId: number; classes: LabelClass[] }) {
  const [queue, setQueue] = useState<ReviewItem[]>([]);
  const [summary, setSummary] = useState<AuditSummary | null>(null);
  const [sample, setSample] = useState<Annotation[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [q, s] = await Promise.all([api.reviewQueue(projectId), api.auditSummary(projectId)]);
      setQueue(q);
      setSummary(s);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const startAudit = async () => {
    setError(null);
    try {
      setSample(await api.auditSample(projectId, 30));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const verdict = async (a: Annotation, v: "correct" | "incorrect") => {
    try {
      await api.auditVerdict(a.id, v);
      setSample((s) => s.filter((x) => x.id !== a.id));
      void load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const current = sample[0];
  const className = (id: number) => classes.find((c) => c.id === id)?.name ?? "?";
  const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
  const proposed = queue.reduce((n, i) => n + i.proposed, 0);

  const lo = summary?.ci95 ? summary.ci95[0] * 100 : 0;
  const hi = summary?.ci95 ? summary.ci95[1] * 100 : 0;
  const axisMax = Math.max(30, Math.ceil((hi + 5) / 10) * 10);
  const within = summary?.target_error != null && summary.ci95 ? summary.ci95[1] <= summary.target_error : false;
  const at = (v: number) => `${(v / axisMax) * 100}%`;

  return (
    <Frame>
      <h3>Review and audit</h3>
      {error && <p className="error">{error}</p>}
      <p>
        <b className="num">{proposed}</b> suggested boxes on <b className="num">{queue.length}</b> images wait for you.
      </p>
      {queue.length > 0 && (
        <Link className="btn" to={`/projects/${projectId}/images/${queue[0].image_id}`}>
          Start review
        </Link>
      )}
      <h4 style={{ marginTop: "1.1rem" }}>Audit of auto-accepted boxes</h4>
      {summary && summary.auto_accepted_total > 0 ? (
        <>
          <p className="muted num">
            {summary.audited} of {summary.auto_accepted_total} checked
          </p>
          {summary.observed_error !== null && summary.ci95 && (
            <>
              <div className="scale" aria-label="Observed error with 95% interval">
                <div className="track" />
                <div className={`ci${within ? " ok" : ""}`} style={{ left: at(lo), width: `calc(${at(hi)} - ${at(lo)})` }} />
                <div className="obs" style={{ left: at(summary.observed_error * 100) }} />
                {summary.target_error !== null && (
                  <>
                    <div className="target" style={{ left: at(summary.target_error * 100) }} />
                    <span className="t-label" style={{ left: at(summary.target_error * 100) }}>
                      target
                    </span>
                  </>
                )}
              </div>
              <div className="scale-axis">
                <span>0%</span>
                <span>{axisMax}% wrong</span>
              </div>
              <p className="num">
                {pct(summary.observed_error)} wrong <span className="muted">(95% interval {pct(summary.ci95[0])} to {pct(summary.ci95[1])})</span>
              </p>
            </>
          )}
        </>
      ) : (
        <p className="muted">No auto-accepted boxes yet. Run auto-label first.</p>
      )}
      {summary && summary.auto_accepted_total > 0 && !current && (
        <button className="secondary" onClick={() => void startAudit()}>
          Check a random sample of 30
        </button>
      )}
      {current && (
        <div>
          <p>
            <span className="num">{sample.length}</span> left. Is this a correct <b>{className(current.class_id)}</b> box?
          </p>
          <Crop ann={current} className="audit-crop" />
          <div className="row">
            <button className="primary" onClick={() => void verdict(current, "correct")}>
              Correct
            </button>
            <button onClick={() => void verdict(current, "incorrect")}>Wrong class or position</button>
          </div>
        </div>
      )}
    </Frame>
  );
}

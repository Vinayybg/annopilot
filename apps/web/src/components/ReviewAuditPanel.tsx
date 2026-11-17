import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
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
      g.strokeStyle = "#ff3b30";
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

  return (
    <section>
      <h3>Review queue and audit</h3>
      {error && <p className="error">{error}</p>}
      <p>
        <b>{proposed}</b> suggested boxes on <b>{queue.length}</b> images wait for review.{" "}
        {queue.length > 0 && (
          <Link className="btn" to={`/projects/${projectId}/images/${queue[0].image_id}`}>
            Start review
          </Link>
        )}
      </p>
      <p className="muted">
        In the editor, Enter accepts a suggested box and Delete rejects it; adjust a box first if it is slightly off.
      </p>

      <h4>Audit of auto-accepted boxes</h4>
      {summary && summary.auto_accepted_total > 0 ? (
        <p>
          {summary.audited} of {summary.auto_accepted_total} checked
          {summary.observed_error !== null && summary.ci95 && (
            <>
              {" "}
              · observed error <b>{pct(summary.observed_error)}</b> (95% interval {pct(summary.ci95[0])}–
              {pct(summary.ci95[1])})
            </>
          )}
          {summary.target_error !== null && <> · target {pct(summary.target_error)}</>}
        </p>
      ) : (
        <p className="muted">No auto-accepted boxes yet. Run auto-label first.</p>
      )}
      {summary && summary.auto_accepted_total > 0 && !current && (
        <button className="btn secondary" onClick={() => void startAudit()}>
          Check a random sample of 30
        </button>
      )}
      {current && (
        <div>
          <p>
            {sample.length} left · is this a correct <b>{className(current.class_id)}</b> box?
          </p>
          <Crop ann={current} className="audit-crop" />
          <p>
            <button className="btn" onClick={() => void verdict(current, "correct")}>
              Correct
            </button>{" "}
            <button className="btn secondary" onClick={() => void verdict(current, "incorrect")}>
              Wrong (class or position)
            </button>
          </p>
        </div>
      )}
    </section>
  );
}

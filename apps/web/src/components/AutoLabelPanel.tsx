import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api/client";
import type { Job } from "../api/types";
import ModelSelect, { loadChoice, type ModelChoice } from "./ModelSelect";

const TARGETS = [0.05, 0.1, 0.2];

export default function AutoLabelPanel({ projectId, onDone }: { projectId: number; onDone: () => void }) {
  const [alpha, setAlpha] = useState(0.05);
  const [review, setReview] = useState(0.3);
  const [model, setModel] = useState<ModelChoice>(loadChoice);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number | null>(null);

  const stop = () => {
    if (timer.current !== null) window.clearInterval(timer.current);
    timer.current = null;
  };

  const poll = useCallback(
    (jobId: number) => {
      stop();
      timer.current = window.setInterval(async () => {
        try {
          const j = await api.getJob(jobId);
          setJob(j);
          if (j.status === "done" || j.status === "failed") {
            stop();
            if (j.status === "done") onDone();
          }
        } catch (e) {
          setError((e as Error).message);
          stop();
        }
      }, 2000);
    },
    [onDone],
  );

  useEffect(() => {
    api
      .latestAutoLabel(projectId)
      .then((j) => {
        setJob(j);
        if (j.status === "queued" || j.status === "running") poll(j.id);
      })
      .catch((e) => {
        if (!(e instanceof ApiError && e.status === 404)) setError((e as Error).message);
      });
    return stop;
  }, [projectId, poll]);

  const start = async () => {
    setError(null);
    try {
      const j = await api.startAutoLabel(projectId, alpha, review, model);
      setJob(j);
      poll(j.id);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const active = job !== null && (job.status === "queued" || job.status === "running");
  const pct = job && job.total > 0 ? Math.round((100 * job.progress) / job.total) : 0;
  const r = job?.result;

  return (
    <section>
      <h3>Auto-label</h3>
      <p className="muted">
        The model labels your unlabeled images. Boxes it is confident about are accepted automatically with a
        controlled error rate; medium-confidence boxes go to a review queue; the rest stay for you to draw.
      </p>
      <p className="row">
        <ModelSelect value={model} onChange={setModel} disabled={active} />
        <label>
          Target error{" "}
          <select value={alpha} onChange={(e) => setAlpha(Number(e.target.value))} disabled={active}>
            {TARGETS.map((t) => (
              <option key={t} value={t}>
                {Math.round(t * 100)}%
              </option>
            ))}
          </select>
        </label>
        <label>
          Review boxes from score{" "}
          <input
            type="number"
            min={0}
            max={1}
            step={0.05}
            value={review}
            onChange={(e) => setReview(Number(e.target.value))}
            disabled={active}
            style={{ width: "5em" }}
          />
        </label>
        <button className="btn" onClick={() => void start()} disabled={active}>
          {active ? "Running…" : "Run auto-label"}
        </button>
      </p>
      {error && <p className="error">{error}</p>}
      {job && active && (
        <p>
          <progress value={job.progress} max={Math.max(job.total, 1)} /> {pct}% · {job.message}
        </p>
      )}
      {job?.status === "failed" && <p className="error">Auto-label failed: {job.message}</p>}
      {r && job?.status === "done" && (
        <ul>
          <li>
            <b>{r.auto_accepted}</b> boxes auto-accepted at a target error of {Math.round(r.alpha * 100)}%
          </li>
          <li>
            <b>{r.proposed_for_review}</b> boxes waiting for your review (open an image to confirm or fix them)
          </li>
          <li className="muted">
            Calibrated on {r.calibration.images} human-labeled images; applied to {r.pool.images} unlabeled images.
          </li>
        </ul>
      )}
    </section>
  );
}

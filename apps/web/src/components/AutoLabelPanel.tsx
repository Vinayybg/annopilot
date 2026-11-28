import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api/client";
import type { Job } from "../api/types";
import Frame from "./Frame";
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
    <Frame className={active ? "scan-frame" : ""}>
      <h3>Auto-label</h3>
      <p className="muted">
        Confident boxes are accepted with a controlled error rate, medium ones wait in the review queue, and the rest stay for you to draw.
      </p>
      <div className="row">
        <ModelSelect value={model} onChange={setModel} disabled={active} />
      </div>
      <div className="row">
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
          Review from score{" "}
          <input type="number" min={0} max={1} step={0.05} value={review} onChange={(e) => setReview(Number(e.target.value))} disabled={active} style={{ width: "5em" }} />
        </label>
        <span className="spacer" />
        <button className="primary" onClick={() => void start()} disabled={active}>
          {active ? "Running…" : "Run auto-label"}
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {job && active && (
        <div>
          <div className="meter scanning">
            <i style={{ width: `${pct}%` }} />
          </div>
          <p className="muted num">
            {pct}% · {job.message}
          </p>
        </div>
      )}
      {job?.status === "failed" && <p className="error">Auto-label failed: {job.message}</p>}
      {r && job?.status === "done" && (
        <>
          <div className="steps">
            <div className="step auto">
              <b>{r.auto_accepted}</b>accepted
            </div>
            <div className="step review">
              <b>{r.proposed_for_review}</b>to review
            </div>
            <div className="step hand">
              <b>{Math.max(0, r.pool.images)}</b>images scanned
            </div>
          </div>
          <p className="muted">
            Target error {Math.round(r.alpha * 100)}%, calibrated on {r.calibration.images} labeled images.
          </p>
        </>
      )}
    </Frame>
  );
}

import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { ModelInfo, Project } from "../api/types";
import DetectionScene from "../components/DetectionScene";
import Frame from "../components/Frame";
import { modelRows, recentProjects } from "../lib/landing";
import "../landing.css";

const SOURCE = "https://github.com/Vinayybg/annopilot";

// Labels are whatever the user types; these show the range, not a fixed list.
const LABELS: [string, string][] = [
  ["bottle", "#e6194b"], ["red car", "#3cb44b"], ["crack in concrete", "#4363d8"], ["parrot", "#f58231"], ["helmet", "#b04fd6"],
  ["vehicle registration plate", "#46f0f0"], ["ripe tomato", "#f032e6"], ["solar panel", "#bcf60c"], ["cigarette", "#e6194b"],
  ["guitar", "#3cb44b"], ["pothole", "#4363d8"], ["hamburger", "#f58231"], ["forklift", "#b04fd6"], ["camera", "#46f0f0"],
];

const LEDGER: { text: string; note: string; val: string; verdict: string; color: string }[] = [
  { text: "Specialist detector on litter it has never seen", note: "300 held-out TACO images, 896 objects", val: "0.342 mAP", verdict: "better than zero-shot (0.171)", color: "#86d07a" },
  { text: "Open-vocabulary model on six new classes", note: "Open Images subset, 80 images, no training", val: "0.776 mAP", verdict: "works without training", color: "#46f0f0" },
  { text: "Auto-accepted boxes that turned out wrong", note: "All 92 checked by hand, target was 10%", val: "17.4%", verdict: "target not met", color: "#ee6b5e" },
  { text: "Seconds per image, model-assisted against by hand", note: "Four people, 40 images each way", val: "51.5 vs 24.1", verdict: "slower, but more complete", color: "#f0b34a" },
];

const STEPS: [string, string, string][] = [
  ["Upload", "Drop in images of anything. Duplicates are caught and rotation is fixed.", "#4363d8"],
  ["Suggest", "Pick a model or leave it on Auto. Your label names are the prompts.", "#46f0f0"],
  ["Review", "Accept, correct or reject with the keyboard. Click an object to box it.", "#f0b34a"],
  ["Audit", "Check a random sample of the auto-accepted boxes and see the real error.", "#b04fd6"],
  ["Export", "COCO, YOLO or Pascal VOC with the images and a quality certificate.", "#86d07a"],
];

export default function LandingPage() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<ModelInfo | null>(null);
  const [infoFailed, setInfoFailed] = useState(false);
  const [projects, setProjects] = useState<Project[]>([]);
  const [thumbs, setThumbs] = useState<Record<number, number | null>>({});

  useEffect(() => {
    api.modelInfo().then(setInfo).catch(() => setInfoFailed(true));
    api
      .listProjects()
      .then(async (list) => {
        const recent = recentProjects(list, 3);
        setProjects(recent);
        const pairs = await Promise.all(
          recent.map(async (p) => [p.id, (await api.listImages(p.id, 1, 0).catch(() => ({ items: [] }))).items[0]?.id ?? null] as const),
        );
        setThumbs(Object.fromEntries(pairs));
      })
      .catch(() => setProjects([]));
  }, []);

  const start = async (e: React.FormEvent) => {
    e.preventDefault();
    const n = name.trim();
    if (!n || busy) return;
    setBusy(true);
    setError(null);
    try {
      const p = await api.createProject(n);
      navigate(`/projects/${p.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const rows = modelRows(info);
  const ribbon = [...LABELS, ...LABELS];

  return (
    <div className="lp">
      <section className="lp-hero">
        <div className="lp-copy">
          <h1>The model does the first pass. You make the call.</h1>
          <p className="lp-lede">
            AnnoPilot draws the first boxes with a detection model, lets you accept or fix each one, and then shows how often the model was wrong. Any labels you define, any kind of image, exported as a standard dataset.
          </p>
          <form className="lp-start" onSubmit={start}>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name your first project" aria-label="Project name" />
            <button type="submit" className="primary" disabled={busy || !name.trim()}>
              {busy ? "Creating…" : "Create project"}
            </button>
          </form>
          {error && <p className="lp-error">{error}</p>}
          <div className="lp-links">
            <Link to="/projects" className="btn">
              Open workspace
            </Link>
            <Link to="/features">See all features</Link>
            <a href={SOURCE} target="_blank" rel="noreferrer">
              View the source
            </a>
          </div>
          <ul className="lp-facts">
            {[
              ["Runs on a laptop CPU", "#46f0f0"],
              ["No hosted AI APIs", "#f58231"],
              ["COCO, YOLO, Pascal VOC", "#86d07a"],
            ].map(([t, c]) => (
              <li key={t} style={{ ["--c" as string]: c }}>
                <i />
                {t}
              </li>
            ))}
          </ul>
        </div>
        <DetectionScene />
      </section>

      <div className="ribbon" aria-label="Examples of labels you could define">
        <div className="ribbon-track">
          {ribbon.map(([t, c], i) => (
            <span key={i} className="pill" style={{ ["--c" as string]: c }} aria-hidden={i >= LABELS.length}>
              <i />
              {t}
            </span>
          ))}
        </div>
      </div>

      <section className="lp-block">
        <h2>What it achieved, and where it fell short</h2>
        <p>Every number was measured with scripts in the repository. The misses are listed with the wins.</p>
        <ul className="ledger">
          {LEDGER.map((r) => (
            <li key={r.text} style={{ ["--c" as string]: r.color }}>
              <span>
                <b>{r.text}</b>
                <small>{r.note}</small>
              </span>
              <span className="val">{r.val}</span>
              <span className="verdict">{r.verdict}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="lp-block">
        <h2>A session from images to dataset</h2>
        <p>Five steps. The first two take a minute; the review is where your time goes.</p>
        <div className="flow">
          <div className="flow-line" aria-hidden />
          <div className="flow-dot" aria-hidden />
          {STEPS.map(([t, d, c]) => (
            <div key={t} className="lp-step" style={{ ["--c" as string]: c }}>
              <h3>{t}</h3>
              <p>{d}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="lp-block lp-split">
        <Frame>
          <h3>Models on this machine</h3>
          {infoFailed ? (
            <p className="muted">The model service did not answer. Everything except suggestions still works.</p>
          ) : info === null ? (
            <p className="muted">Checking…</p>
          ) : (
            <ul className="rows">
              {rows.map((r) => (
                <li key={r.id}>
                  <i className={`led ${r.ready ? "on" : ""}`} title={r.ready ? "Ready" : "Weights missing"} />
                  <span className="name">{r.name}</span>
                  <span className="route">{r.route}</span>
                </li>
              ))}
            </ul>
          )}
        </Frame>
        <Frame>
          <h3>Pick up where you left off</h3>
          {projects.length === 0 ? (
            <p className="muted">No projects yet. Name one above and upload some images.</p>
          ) : (
            <ul className="rows">
              {projects.map((p) => (
                <li key={p.id}>
                  <span className="lp-thumb" style={thumbs[p.id] ? { backgroundImage: `url(${api.thumbnailUrl(thumbs[p.id] as number)})` } : undefined} />
                  <span className="name">{p.name}</span>
                  <Link to={`/projects/${p.id}`}>Open</Link>
                </li>
              ))}
            </ul>
          )}
          <p style={{ marginTop: "0.8rem" }}>
            <Link to="/projects">All projects</Link>
          </p>
        </Frame>
      </section>

      <footer className="lp-foot">
        <span>AnnoPilot, built for the AI Vision course at SRH University Heidelberg</span>
        <a href={SOURCE} target="_blank" rel="noreferrer">
          Source and documentation
        </a>
        <span>Apache-2.0</span>
      </footer>
    </div>
  );
}

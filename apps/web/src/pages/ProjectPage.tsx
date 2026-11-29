import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, CLASS_COLORS } from "../api/client";
import AutoLabelPanel from "../components/AutoLabelPanel";
import DatasetCheckPanel from "../components/DatasetCheckPanel";
import EffortPanel from "../components/EffortPanel";
import ReviewAuditPanel from "../components/ReviewAuditPanel";
import CountUp from "../components/CountUp";
import Frame from "../components/Frame";
import type { Certificate, ImageItem, Project } from "../api/types";

export default function ProjectPage() {
  const projectId = Number(useParams().projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [images, setImages] = useState<ImageItem[]>([]);
  const [total, setTotal] = useState(0);
  const [className, setClassName] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [cert, setCert] = useState<Certificate | null>(null);
  const [over, setOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const reload = useCallback(async () => {
    try {
      const [p, page, c] = await Promise.all([
        api.getProject(projectId),
        api.listImages(projectId),
        api.exportPreview(projectId),
      ]);
      setProject(p);
      setCert(c);
      setImages(page.items);
      setTotal(page.total);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [projectId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const upload = async (files: File[]) => {
    if (files.length === 0) return;
    setBusy(true);
    setMessage(null);
    try {
      // Upload in batches so a big folder does not become one giant request.
      let uploaded = 0;
      let skipped = 0;
      for (let i = 0; i < files.length; i += 20) {
        const res = await api.uploadImages(projectId, files.slice(i, i + 20));
        uploaded += res.uploaded.length;
        skipped += res.skipped.length;
        setMessage(`Uploading… ${Math.min(i + 20, files.length)} / ${files.length}`);
      }
      setMessage(`Uploaded ${uploaded} image(s)${skipped ? `, skipped ${skipped} (duplicates or invalid)` : ""}.`);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const addClass = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!project || !className.trim()) return;
    try {
      const color = CLASS_COLORS[project.classes.length % CLASS_COLORS.length];
      await api.createClass(projectId, className.trim(), color);
      setClassName("");
      setError(null);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const importClasses = async () => {
    try {
      await api.importModelClasses(projectId);
      setError(null);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const removeClass = async (id: number) => {
    try {
      await api.deleteClass(projectId, id);
      setError(null);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (!project) return <div className="page">{error ? <p className="error">{error}</p> : "Loading…"}</div>;

  const share = Math.round((cert?.human_verified_share ?? 0) * 100);
  const ready = cert !== null && cert.annotations > 0;

  return (
    <div className="page">
      <p className="crumbs">
        <Link to="/projects">Projects</Link>
        <span className="sep">/</span>
        <span className="here">{project.name}</span>
      </p>
      <h2>{project.name}</h2>
      {error && <p className="error">{error}</p>}

      <div className="stat-strip">
        <div className="stat">
          <b><CountUp value={total} /></b>
          <span>images</span>
        </div>
        <div className="stat lens">
          <b><CountUp value={cert?.annotations ?? 0} /></b>
          <span>accepted boxes</span>
        </div>
        <div className="stat">
          <b><CountUp value={project.classes.length} /></b>
          <span>labels</span>
        </div>
        <div className="stat good">
          <b><CountUp value={share} suffix="%" /></b>
          <span>checked by a person</span>
        </div>
      </div>

      <div className="project-layout">
        <div className="stack">
          <Frame>
            <div className="frame-head">
              <h3>Images</h3>
              <span className="muted num">{total}</span>
            </div>
            <div
              className={`dropzone${over ? " over" : ""}${busy ? " busy" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setOver(true);
              }}
              onDragLeave={() => setOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setOver(false);
                void upload(Array.from(e.dataTransfer.files));
              }}
              onClick={() => fileInput.current?.click()}
            >
              <i className="corner tl" />
              <i className="corner tr" />
              <i className="corner bl" />
              <i className="corner br" />
              {busy ? "Uploading…" : "Drop images here, or click to choose files"}
              <input
                ref={fileInput}
                type="file"
                accept="image/*"
                multiple
                hidden
                onChange={(e) => {
                  void upload(Array.from(e.target.files ?? []));
                  e.target.value = "";
                }}
              />
            </div>
            {message && <p className="muted">{message}</p>}
            <div className="grid">
              {images.map((im) => (
                <Link key={im.id} to={`/projects/${projectId}/images/${im.id}`} className="thumb" title={im.filename}>
                  <img src={api.thumbnailUrl(im.id)} alt={im.filename} loading="lazy" />
                </Link>
              ))}
            </div>
            {total > images.length && <p className="muted">Showing the first {images.length} images.</p>}
          </Frame>
        </div>

        <div className="stack side-stack">
          <Frame>
            <h3>Labels</h3>
            <p className="muted">Use any words. The open-vocabulary model searches for exactly these.</p>
            <ul className="chips">
              {project.classes.map((c, i) => (
                <li key={c.id} className="chip" style={{ borderLeftColor: c.color }}>
                  {i < 9 && <kbd>{i + 1}</kbd>} {c.name}
                  <button className="chip-x" aria-label={`Delete class ${c.name}`} onClick={() => void removeClass(c.id)}>
                    ×
                  </button>
                </li>
              ))}
            </ul>
            <form className="row" onSubmit={addClass}>
              <input value={className} onChange={(e) => setClassName(e.target.value)} placeholder="e.g. bottle, red car, crack" aria-label="New label" />
              <button type="submit">Add label</button>
            </form>
            <button type="button" className="ghost" onClick={() => void importClasses()} title="Add the labels the trained specialist detector knows">
              Add the specialist's labels
            </button>
          </Frame>

          <AutoLabelPanel projectId={projectId} onDone={() => void reload()} />

          <ReviewAuditPanel key={cert?.annotations ?? 0} projectId={projectId} classes={project.classes} />

          <EffortPanel key={cert?.annotations ?? 0} projectId={projectId} />

          <DatasetCheckPanel key={cert?.annotations ?? 0} projectId={projectId} />

          <Frame>
            <h3>Export</h3>
            {ready ? (
              <>
                <p className="muted num">
                  {cert.annotations} boxes on {cert.images} images · {share}% checked
                </p>
                <div className="export-formats">
                  <a className="btn" href={api.exportUrl(projectId, "?max_side=1024", "coco")} download>
                    COCO
                  </a>
                  <a className="btn" href={api.exportUrl(projectId, "?max_side=1024", "yolo")} download>
                    YOLO
                  </a>
                  <a className="btn" href={api.exportUrl(projectId, "?max_side=1024", "voc")} download>
                    Pascal VOC
                  </a>
                </div>
                <p className="muted">
                  Images are shrunk to 1024 px.{" "}
                  <a href={api.exportUrl(projectId)} download>
                    Full size COCO
                  </a>{" "}
                  ·{" "}
                  <a href={api.exportUrl(projectId, "?include_images=false")} download>
                    COCO annotations only
                  </a>
                </p>
              </>
            ) : (
              <p className="muted">Nothing to export yet. Accepted boxes appear here.</p>
            )}
          </Frame>
        </div>
      </div>
    </div>
  );
}

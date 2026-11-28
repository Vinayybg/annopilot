import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, CLASS_COLORS } from "../api/client";
import AutoLabelPanel from "../components/AutoLabelPanel";
import EffortPanel from "../components/EffortPanel";
import ReviewAuditPanel from "../components/ReviewAuditPanel";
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

  return (
    <div className="page">
      <p>
        <Link to="/">← Projects</Link>
      </p>
      <h2>{project.name}</h2>
      {error && <p className="error">{error}</p>}

      <section>
        <h3>Label classes</h3>
        <ul className="chips">
          {project.classes.map((c, i) => (
            <li key={c.id} className="chip" style={{ borderColor: c.color }}>
              <span className="swatch" style={{ background: c.color }} />
              {i < 9 && <kbd>{i + 1}</kbd>} {c.name}
              <button className="chip-x" aria-label={`Delete class ${c.name}`} onClick={() => void removeClass(c.id)}>
                ×
              </button>
            </li>
          ))}
        </ul>
        <form className="row" onSubmit={addClass}>
          <input value={className} onChange={(e) => setClassName(e.target.value)} placeholder="Any label, e.g. bottle, red car, crack" />
          <button type="submit">Add class</button>
          <button type="button" onClick={() => void importClasses()} title="Optional: add the nine litter classes the specialist detector was trained on">
            Add the specialist's litter classes
          </button>
        </form>
      </section>

      <AutoLabelPanel projectId={projectId} onDone={() => void reload()} />

      <ReviewAuditPanel key={cert?.annotations ?? 0} projectId={projectId} classes={project.classes} />

      <EffortPanel key={cert?.annotations ?? 0} projectId={projectId} />

      <section>
        <h3>Export</h3>
        {cert && cert.annotations > 0 ? (
          <p>
            <a className="btn" href={api.exportUrl(projectId, "?max_side=1024")} download>
              Download COCO zip (compact, 1024 px)
            </a>{" "}
            <a className="btn secondary" href={api.exportUrl(projectId)} download>
              Full size
            </a>{" "}
            <a className="btn secondary" href={api.exportUrl(projectId, "?include_images=false")} download>
              Annotations only
            </a>{" "}
            <span className="muted">
              {cert.annotations} annotations on {cert.images} images ·{" "}
              {Math.round((cert.human_verified_share ?? 0) * 100)}% human-verified
            </span>
          </p>
        ) : (
          <p className="muted">Nothing to export yet. Accepted annotations appear here.</p>
        )}
        <h3>Images ({total})</h3>
        <div
          className="dropzone"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            void upload(Array.from(e.dataTransfer.files));
          }}
          onClick={() => fileInput.current?.click()}
        >
          {busy ? "Uploading…" : "Drop images here or click to choose files"}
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
      </section>
    </div>
  );
}

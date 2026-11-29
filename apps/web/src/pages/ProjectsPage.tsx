import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { ImageItem, Project } from "../api/types";
import Frame from "../components/Frame";

type Peek = { total: number; items: ImageItem[] };

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [peek, setPeek] = useState<Record<number, Peek>>({});
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const list = await api.listProjects();
      setProjects(list);
      const pairs = await Promise.all(
        list.map(async (p) => [p.id, await api.listImages(p.id, 4, 0).catch(() => ({ items: [], total: 0 }))] as const),
      );
      setPeek(Object.fromEntries(pairs.map(([id, pg]) => [id, { total: pg.total, items: pg.items }])));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await api.createProject(name.trim());
      setName("");
      setError(null);
      await load();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const remove = async (p: Project) => {
    if (!window.confirm(`Delete project "${p.name}" with all images and annotations?`)) return;
    await api.deleteProject(p.id);
    await load();
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2>Projects</h2>
          <p>Each project has its own labels. Upload images, let the model suggest boxes, then confirm or correct them.</p>
        </div>
        <form className="create-form" onSubmit={create}>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="New project name" aria-label="New project name" />
          <button type="submit" className="primary">
            Create project
          </button>
        </form>
      </div>
      {error && <p className="error">{error}</p>}
      {projects === null ? (
        <p className="muted">Loading…</p>
      ) : projects.length === 0 ? (
        <Frame className="empty-state">
          <p>No projects yet. Name one above, then upload the images you want to label.</p>
        </Frame>
      ) : (
        <ul className="project-grid">
          {projects.map((p) => {
            const pk = peek[p.id];
            return (
              <li key={p.id} className="frame project">
                <i className="mark tl" />
                <i className="mark tr" />
                <i className="mark bl" />
                <i className="mark br" />
                <Link to={`/projects/${p.id}`} className="project-link">
                  <div className="mosaic">
                    {pk && pk.items.length > 0 ? (
                      pk.items.map((im) => <span key={im.id} style={{ backgroundImage: `url(${api.thumbnailUrl(im.id)})` }} />)
                    ) : (
                      <span className="empty">No images yet</span>
                    )}
                  </div>
                  <div className="spectrum" aria-hidden>
                    {(p.classes.length ? p.classes : [{ id: 0, color: "#36414a" }]).slice(0, 12).map((c) => (
                      <i key={c.id} style={{ background: c.color }} />
                    ))}
                  </div>
                  <div className="project-body">
                    <span className="project-title">{p.name}</span>
                    <div className="class-dots">
                      {p.classes.length === 0 && <span>No labels yet</span>}
                      {p.classes.slice(0, 6).map((c) => (
                        <span key={c.id}>
                          <i style={{ background: c.color }} />
                          {c.name}
                        </span>
                      ))}
                      {p.classes.length > 6 && <span>+{p.classes.length - 6} more</span>}
                    </div>
                  </div>
                </Link>
                <div className="project-foot">
                  <span className="num">
                    {pk?.total ?? 0} images · {p.classes.length} labels
                  </span>
                  <button onClick={() => void remove(p)} className="ghost danger">
                    Delete
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

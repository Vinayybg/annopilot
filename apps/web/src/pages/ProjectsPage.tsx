import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Project } from "../api/types";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = () =>
    api
      .listProjects()
      .then(setProjects)
      .catch((e: Error) => setError(e.message));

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
      <h2>Projects</h2>
      <form className="row" onSubmit={create}>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="New project name"
          aria-label="New project name"
        />
        <button type="submit" className="primary">
          Create project
        </button>
      </form>
      {error && <p className="error">{error}</p>}
      {projects === null ? (
        <p className="muted">Loading…</p>
      ) : projects.length === 0 ? (
        <p className="muted">No projects yet. Create one to start annotating.</p>
      ) : (
        <ul className="cards">
          {projects.map((p) => (
            <li key={p.id} className="card">
              <Link to={`/projects/${p.id}`} className="card-title">
                {p.name}
              </Link>
              <span className="muted">{p.classes.length} classes</span>
              <button onClick={() => void remove(p)} className="danger">
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

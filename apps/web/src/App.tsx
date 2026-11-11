import { Link, Route, Routes } from "react-router-dom";
import EditorPage from "./pages/EditorPage";
import ProjectPage from "./pages/ProjectPage";
import ProjectsPage from "./pages/ProjectsPage";

export default function App() {
  return (
    <>
      <nav className="topbar">
        <Link to="/" className="brand">
          AnnoPilot
        </Link>
        <span className="muted">AI-assisted image annotation</span>
      </nav>
      <Routes>
        <Route path="/" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<ProjectPage />} />
        <Route path="/projects/:projectId/images/:imageId" element={<EditorPage />} />
        <Route path="*" element={<div className="page">Page not found.</div>} />
      </Routes>
    </>
  );
}

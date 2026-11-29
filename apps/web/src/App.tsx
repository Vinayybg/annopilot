import { Link, NavLink, Route, Routes } from "react-router-dom";
import FeaturesPage from "./pages/FeaturesPage";
import EditorPage from "./pages/EditorPage";
import LandingPage from "./pages/LandingPage";
import ProjectPage from "./pages/ProjectPage";
import ProjectsPage from "./pages/ProjectsPage";

function Reticle() {
  return (
    <svg className="reticle" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
      <path d="M3 10V3h7M22 3h7v7M29 22v7h-7M10 29H3v-7" />
      <circle cx="16" cy="16" r="4" />
      <path d="M16 6v4M16 22v4M6 16h4M22 16h4" strokeWidth="1.5" />
    </svg>
  );
}

export default function App() {
  return (
    <div className="app">
      <nav className="topbar">
        <Link to="/" className="brand">
          <Reticle />
          AnnoPilot
        </Link>
        <span className="spacer" />
        <NavLink to="/features" className="navlink">
          Features
        </NavLink>
        <NavLink to="/projects" className="navlink">
          Projects
        </NavLink>
        <a href="https://github.com/Vinayybg/annopilot" target="_blank" rel="noreferrer" className="navlink">
          Source
        </a>
      </nav>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/features" element={<FeaturesPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<ProjectPage />} />
        <Route path="/projects/:projectId/images/:imageId" element={<EditorPage />} />
        <Route path="*" element={<div className="page">Page not found.</div>} />
      </Routes>
    </div>
  );
}

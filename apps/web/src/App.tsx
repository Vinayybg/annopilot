import { useEffect, useState } from "react";

type Health = "checking" | "ok" | "down";

export default function App() {
  const [health, setHealth] = useState<Health>("checking");

  useEffect(() => {
    fetch("/api/healthz")
      .then((r) => (r.ok ? setHealth("ok") : setHealth("down")))
      .catch(() => setHealth("down"));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>AnnoPilot</h1>
      <p>AI-assisted image annotation platform (early development).</p>
      <p>
        API status: <strong>{health}</strong>
      </p>
    </main>
  );
}

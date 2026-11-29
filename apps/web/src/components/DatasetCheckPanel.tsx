import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import Frame from "./Frame";
import type { DatasetCheck } from "../api/types";

/** Looks for label problems before training: thin labels, tiny or doubled boxes, unlabeled images. */
export default function DatasetCheckPanel({ projectId }: { projectId: number }) {
  const [c, setC] = useState<DatasetCheck | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      setC(await api.datasetCheck(projectId));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const most = c ? Math.max(1, ...c.per_class.map((x) => x.boxes)) : 1;
  const link = (imageId: number, text: string) => (
    <Link to={`/projects/${projectId}/images/${imageId}`}>{text}</Link>
  );

  return (
    <Frame>
      <h3>Dataset check</h3>
      <p className="muted" style={{ marginTop: 0 }}>
        Looks for label problems before you train on this data. It counts the boxes that would be exported.
      </p>
      <button onClick={() => void run()} disabled={busy}>
        {busy ? "Checking…" : c ? "Check again" : "Check dataset"}
      </button>
      {error && <p className="error">{error}</p>}
      {c && (
        <>
          <p className="num" style={{ marginBottom: "0.4rem" }}>
            {c.boxes} boxes on {c.images} images
          </p>
          {c.per_class.map((x) => (
            <div key={x.class_id} style={{ display: "flex", alignItems: "center", gap: "0.5rem", margin: "0.2rem 0" }}>
              <span style={{ width: "9rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{x.name}</span>
              <span style={{ flex: 1, background: "var(--raised)", height: 8, borderRadius: 2 }}>
                <span style={{ display: "block", height: 8, borderRadius: 2, width: `${(x.boxes / most) * 100}%`, background: x.color }} />
              </span>
              <span className="num" style={{ width: "3rem", textAlign: "right" }}>
                {x.boxes}
              </span>
            </div>
          ))}
          {c.findings.length === 0 ? (
            <p style={{ color: "var(--lens)" }}>No problems found.</p>
          ) : (
            <ul style={{ paddingLeft: "1.1rem" }}>
              {c.findings.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
          {c.tiny.examples.length > 0 && (
            <details>
              <summary>Tiny boxes ({c.tiny.total})</summary>
              {c.tiny.examples.map((t) => (
                <div key={t.annotation_id}>
                  {link(t.image_id, t.filename)} <span className="num">{t.width}×{t.height} px</span>
                </div>
              ))}
            </details>
          )}
          {c.duplicates.examples.length > 0 && (
            <details>
              <summary>Doubled boxes ({c.duplicates.total})</summary>
              {c.duplicates.examples.map((d) => (
                <div key={d.annotation_ids.join("-")}>
                  {link(d.image_id, d.filename)} <span className="num">overlap {Math.round(d.iou * 100)}%</span>
                </div>
              ))}
            </details>
          )}
          {c.empty_images.examples.length > 0 && (
            <details>
              <summary>Images without boxes ({c.empty_images.total})</summary>
              {c.empty_images.examples.map((i) => (
                <div key={i.image_id}>{link(i.image_id, i.filename)}</div>
              ))}
            </details>
          )}
        </>
      )}
    </Frame>
  );
}

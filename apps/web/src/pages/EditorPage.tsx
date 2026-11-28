import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Image as KImage, Layer, Rect, Stage, Text, Transformer } from "react-konva";
import type Konva from "konva";
import { api } from "../api/client";
import type { Annotation, Box, ImageItem, Project } from "../api/types";
import ModelSelect, { loadChoice, type ModelChoice } from "../components/ModelSelect";
import { boxFromPoints, clampBox, fitView, zoomAt, type View } from "../lib/geometry";

export default function EditorPage() {
  const params = useParams();
  const projectId = Number(params.projectId);
  const imageId = Number(params.imageId);
  const navigate = useNavigate();

  const [project, setProject] = useState<Project | null>(null);
  const [images, setImages] = useState<ImageItem[]>([]);
  const [annotations, setAnnotations] = useState<Annotation[]>([]);
  const [bitmap, setBitmap] = useState<HTMLImageElement | null>(null);
  const [activeClass, setActiveClass] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [draft, setDraft] = useState<Box | null>(null);
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 });
  const [size, setSize] = useState({ w: 800, h: 600 });
  const [error, setError] = useState<string | null>(null);
  const [suggesting, setSuggesting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [model, setModel] = useState<ModelChoice>(loadChoice);

  const wrap = useRef<HTMLDivElement>(null);
  const rects = useRef<Map<number, Konva.Rect>>(new Map());
  const transformer = useRef<Konva.Transformer>(null);
  const dragStart = useRef<{ x: number; y: number } | null>(null);
  const panning = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  const visible = useMemo(() => annotations.filter((a) => a.status !== "rejected"), [annotations]);
  const proposedCount = visible.filter((a) => a.status === "proposed").length;
  const image = images.find((i) => i.id === imageId) ?? null;
  const index = images.findIndex((i) => i.id === imageId);
  const colorOf = useMemo(() => {
    const m = new Map(project?.classes.map((c) => [c.id, c.color]));
    return (id: number) => m.get(id) ?? "#ffffff";
  }, [project]);
  const nameOf = (id: number) => project?.classes.find((c) => c.id === id)?.name ?? "?";

  useEffect(() => {
    void Promise.all([api.getProject(projectId), api.listImages(projectId)])
      .then(([p, page]) => {
        setProject(p);
        setImages(page.items);
        setActiveClass((cur) => cur ?? p.classes[0]?.id ?? null);
      })
      .catch((e: Error) => setError(e.message));
  }, [projectId]);

  useEffect(() => {
    setSelected(null);
    setNotice(null);
    setAnnotations([]);
    setBitmap(null);
    void api.listAnnotations(imageId).then(setAnnotations).catch((e: Error) => setError(e.message));
    const img = new window.Image();
    img.onload = () => setBitmap(img);
    img.src = api.imageUrl(imageId);
  }, [imageId]);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    if (image) setView(fitView(size.w, size.h, image.width, image.height));
  }, [image, size.w, size.h]);

  useEffect(() => {
    const node = selected !== null ? rects.current.get(selected) : undefined;
    transformer.current?.nodes(node ? [node] : []);
    transformer.current?.getLayer()?.batchDraw();
  }, [selected, annotations, view]);

  const go = useCallback(
    (delta: number) => {
      const next = images[index + delta];
      if (next) navigate(`/projects/${projectId}/images/${next.id}`);
    },
    [images, index, navigate, projectId],
  );

  const goReview = useCallback(async () => {
    try {
      const queue = (await api.reviewQueue(projectId)).filter((q) => q.image_id !== imageId);
      const next = queue.find((q) => q.image_id > imageId) ?? queue[0];
      if (next) navigate(`/projects/${projectId}/images/${next.image_id}`);
      else setNotice("Review queue is empty.");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [projectId, imageId, navigate]);

  const replace = useCallback((updated: Annotation) => {
    setAnnotations((a) => a.map((x) => (x.id === updated.id ? updated : x)));
  }, []);

  // Deleting a model proposal rejects it (kept for quality statistics); anything else is deleted.
  const remove = useCallback(
    async (id: number) => {
      const target = annotations.find((x) => x.id === id);
      if (target?.status === "proposed") {
        replace(await api.updateAnnotation(id, { status: "rejected" }));
      } else {
        await api.deleteAnnotation(id);
        setAnnotations((a) => a.filter((x) => x.id !== id));
      }
      setSelected(null);
    },
    [annotations, replace],
  );

  const accept = useCallback(
    async (id: number) => {
      replace(await api.updateAnnotation(id, { status: "accepted" }));
    },
    [replace],
  );

  const acceptAll = async () => {
    const todo = annotations.filter((a) => a.status === "proposed");
    for (const a of todo) replace(await api.updateAnnotation(a.id, { status: "accepted" }));
  };

  const suggest = async () => {
    setSuggesting(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.suggest(imageId, 0.1, model);
      setAnnotations(await api.listAnnotations(imageId));
      const ignored = Object.entries(res.unmapped)
        .map(([name, n]) => `${name} ×${n}`)
        .join(", ");
      setNotice(
        `${res.created.length} suggestion(s) from ${res.model_name}` +
          (ignored ? `. Ignored (no matching class in this project): ${ignored}` : ""),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSuggesting(false);
    }
  };

  const changeClass = useCallback(
    async (classId: number) => {
      setActiveClass(classId);
      if (selected !== null) {
        const wasProposed = annotations.find((x) => x.id === selected)?.status === "proposed";
        replace(
          await api.updateAnnotation(selected, {
            class_id: classId,
            ...(wasProposed ? { status: "accepted" as const } : {}),
          }),
        );
      }
    },
    [selected, annotations, replace],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "INPUT") return;
      if (e.key === "Delete" || e.key === "Backspace") {
        if (selected !== null) void remove(selected);
      } else if (e.key === "Enter") {
        if (selected !== null) void accept(selected);
      } else if (e.key === "Escape") {
        setSelected(null);
        setDraft(null);
        dragStart.current = null;
      } else if (e.key === "n") void goReview();
      else if (e.key === "ArrowRight" || e.key === "d") go(1);
      else if (e.key === "ArrowLeft" || e.key === "a") go(-1);
      else if (/^[1-9]$/.test(e.key)) {
        const c = project?.classes[Number(e.key) - 1];
        if (c) void changeClass(c.id);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected, project, go, goReview, remove, changeClass, accept]);

  const imagePoint = (stage: Konva.Stage) => {
    const p = stage.getPointerPosition();
    return p ? { x: (p.x - view.x) / view.scale, y: (p.y - view.y) / view.scale } : null;
  };

  const onMouseDown = (e: Konva.KonvaEventObject<MouseEvent>) => {
    const stage = e.target.getStage();
    if (!stage) return;
    if (e.evt.button === 1 || e.evt.button === 2 || e.evt.shiftKey) {
      const p = stage.getPointerPosition();
      if (p) panning.current = { x: p.x, y: p.y, vx: view.x, vy: view.y };
      return;
    }
    // Only start drawing on the empty canvas / background image.
    if (e.target !== stage && e.target.className !== "Image") return;
    setSelected(null);
    const pt = imagePoint(stage);
    if (pt && activeClass !== null) dragStart.current = pt;
  };

  const onMouseMove = (e: Konva.KonvaEventObject<MouseEvent>) => {
    const stage = e.target.getStage();
    if (!stage) return;
    if (panning.current) {
      const p = stage.getPointerPosition();
      if (p) setView((v) => ({ ...v, x: panning.current!.vx + p.x - panning.current!.x, y: panning.current!.vy + p.y - panning.current!.y }));
      return;
    }
    if (!dragStart.current) return;
    const pt = imagePoint(stage);
    if (pt) setDraft(boxFromPoints(dragStart.current, pt));
  };

  const onMouseUp = async () => {
    panning.current = null;
    const box = draft;
    dragStart.current = null;
    setDraft(null);
    if (!box || !image || activeClass === null) return;
    const clamped = clampBox(box, image.width, image.height, 4 / view.scale);
    if (!clamped) return;
    try {
      const created = await api.createAnnotation(imageId, { class_id: activeClass, bbox: clamped });
      setAnnotations((a) => [...a, created]);
      setSelected(created.id);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const onWheel = (e: Konva.KonvaEventObject<WheelEvent>) => {
    e.evt.preventDefault();
    const stage = e.target.getStage();
    const p = stage?.getPointerPosition();
    if (!p) return;
    setView((v) => zoomAt(v, p, e.evt.deltaY < 0 ? 1.1 : 1 / 1.1));
  };

  const commit = async (a: Annotation, node: Konva.Rect) => {
    if (!image) return;
    const sx = node.scaleX();
    const sy = node.scaleY();
    node.scaleX(1);
    node.scaleY(1);
    const raw = { x: node.x(), y: node.y(), w: Math.abs(node.width() * sx), h: Math.abs(node.height() * sy) };
    const box = clampBox(raw, image.width, image.height);
    if (!box) {
      node.x(a.bbox.x);
      node.y(a.bbox.y);
      node.width(a.bbox.w);
      node.height(a.bbox.h);
      return;
    }
    try {
      replace(
        await api.updateAnnotation(a.id, {
          bbox: box,
          ...(a.status === "proposed" ? { status: "accepted" as const } : {}),
        }),
      );
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (!project || !image) return <div className="page">{error ? <p className="error">{error}</p> : "Loading…"}</div>;

  return (
    <div className="editor">
      <header className="editor-bar">
        <Link to={`/projects/${projectId}`}>← {project.name}</Link>
        <span className="muted">
          {index + 1} / {images.length} · {image.filename}
        </span>
        <span className="spacer" />
        <ModelSelect value={model} onChange={setModel} disabled={suggesting} />
        <button className="primary" onClick={() => void suggest()} disabled={suggesting}>
          {suggesting ? "Detecting…" : "Suggest boxes"}
        </button>
        {proposedCount > 0 && <button onClick={() => void acceptAll()}>Accept all ({proposedCount})</button>}
        <button onClick={() => void goReview()} title="Jump to the next image with suggestions (N)">
          Next to review →
        </button>
        <button onClick={() => go(-1)} disabled={index <= 0}>
          ← Prev
        </button>
        <button onClick={() => go(1)} disabled={index >= images.length - 1}>
          Next →
        </button>
        <button onClick={() => setView(fitView(size.w, size.h, image.width, image.height))}>Fit</button>
      </header>
      <div className="editor-body">
        <aside className="side">
          <h4>Classes</h4>
          {project.classes.length === 0 && <p className="muted">Add classes on the project page first.</p>}
          <ul className="class-list">
            {project.classes.map((c, i) => (
              <li key={c.id}>
                <button
                  className={c.id === activeClass ? "class-btn active" : "class-btn"}
                  onClick={() => void changeClass(c.id)}
                >
                  <span className="swatch" style={{ background: c.color }} />
                  {i < 9 && <kbd>{i + 1}</kbd>} {c.name}
                </button>
              </li>
            ))}
          </ul>
          <h4>Boxes ({visible.length})</h4>
          <ul className="box-list">
            {visible.map((a) => (
              <li key={a.id}>
                <button className={a.id === selected ? "box-btn active" : "box-btn"} onClick={() => setSelected(a.id)}>
                  <span className="swatch" style={{ background: colorOf(a.class_id) }} />
                  {nameOf(a.class_id)}
                  {a.status === "proposed" && a.score !== null && (
                    <span className="muted"> · {Math.round(a.score * 100)}%</span>
                  )}
                </button>
                {a.status === "proposed" && (
                  <button className="chip-x" aria-label="Accept box" onClick={() => void accept(a.id)}>
                    ✓
                  </button>
                )}
                <button className="chip-x" aria-label="Delete box" onClick={() => void remove(a.id)}>
                  ×
                </button>
              </li>
            ))}
          </ul>
          <p className="hint">
            Drag to draw · click a box to select · <kbd>Enter</kbd> accepts a suggestion · <kbd>Del</kbd> removes/rejects · <kbd>1</kbd>–<kbd>9</kbd> class · <kbd>A</kbd>/<kbd>D</kbd> prev/next · <kbd>N</kbd> next to review · wheel zoom · shift-drag pan
          </p>
          {notice && <p className="muted">{notice}</p>}
          {error && <p className="error">{error}</p>}
        </aside>
        <div className="stage-wrap" ref={wrap} onContextMenu={(e) => e.preventDefault()}>
          <Stage
            width={size.w}
            height={size.h}
            x={view.x}
            y={view.y}
            scaleX={view.scale}
            scaleY={view.scale}
            onMouseDown={onMouseDown}
            onMouseMove={onMouseMove}
            onMouseUp={() => void onMouseUp()}
            onWheel={onWheel}
            style={{ cursor: activeClass === null ? "default" : "crosshair" }}
          >
            <Layer>
              {bitmap && <KImage image={bitmap} width={image.width} height={image.height} />}
              {visible.map((a) => (
                <Rect
                  key={a.id}
                  ref={(n) => {
                    if (n) rects.current.set(a.id, n);
                    else rects.current.delete(a.id);
                  }}
                  x={a.bbox.x}
                  y={a.bbox.y}
                  width={a.bbox.w}
                  height={a.bbox.h}
                  stroke={colorOf(a.class_id)}
                  strokeWidth={2 / view.scale}
                  strokeScaleEnabled={false}
                  fill={colorOf(a.class_id) + (a.id === selected ? "44" : "22")}
                  dash={a.status === "proposed" ? [6 / view.scale, 4 / view.scale] : undefined}
                  draggable
                  onClick={() => setSelected(a.id)}
                  onTap={() => setSelected(a.id)}
                  onDragEnd={(e) => void commit(a, e.target as Konva.Rect)}
                  onTransformEnd={(e) => void commit(a, e.target as Konva.Rect)}
                />
              ))}
              {visible
                .filter((a) => a.status === "proposed" && a.score !== null)
                .map((a) => (
                  <Text
                    key={`score-${a.id}`}
                    x={a.bbox.x}
                    y={a.bbox.y - 16 / view.scale}
                    text={`${nameOf(a.class_id)} ${Math.round((a.score ?? 0) * 100)}%`}
                    fontSize={13 / view.scale}
                    fill={colorOf(a.class_id)}
                    listening={false}
                  />
                ))}
              {draft && (
                <Rect
                  {...draft}
                  width={draft.w}
                  height={draft.h}
                  stroke={activeClass !== null ? colorOf(activeClass) : "#fff"}
                  strokeWidth={2 / view.scale}
                  dash={[6 / view.scale, 4 / view.scale]}
                  listening={false}
                />
              )}
              <Transformer ref={transformer} rotateEnabled={false} keepRatio={false} flipEnabled={false} ignoreStroke />
            </Layer>
          </Stage>
        </div>
      </div>
    </div>
  );
}

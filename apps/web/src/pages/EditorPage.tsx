import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Image as KImage, Layer, Rect, Stage, Text, Transformer } from "react-konva";
import Konva from "konva";
import { api } from "../api/client";
import type { Annotation, Box, ImageItem, Project } from "../api/types";
import ModelSelect, { loadChoice, type ModelChoice } from "../components/ModelSelect";
import { boxFromPoints, clampBox, fitView, zoomAt, type View } from "../lib/geometry";
import { clampScore, isShown, loadMinScore, nextToReview, saveMinScore } from "../lib/review";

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
  const [pointMode, setPointMode] = useState(false);
  const [pointing, setPointing] = useState(false);
  const [model, setModel] = useState<ModelChoice>(loadChoice);
  const [minScore, setMinScore] = useState<number>(loadMinScore);
  const minScoreRef = useRef(minScore);

  const wrap = useRef<HTMLDivElement>(null);
  const rects = useRef<Map<number, Konva.Rect>>(new Map());
  const transformer = useRef<Konva.Transformer>(null);
  const dragStart = useRef<{ x: number; y: number } | null>(null);
  const clickAt = useRef<{ x: number; y: number } | null>(null);
  const panning = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  const visible = useMemo(() => annotations.filter((a) => isShown(a, minScore)), [annotations, minScore]);
  const proposedCount = visible.filter((a) => a.status === "proposed").length;
  const hiddenCount = annotations.filter((a) => a.status === "proposed" && !isShown(a, minScore)).length;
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
    void api
      .listAnnotations(imageId)
      .then((list) => {
        setAnnotations(list);
        setSelected(nextToReview(list, minScoreRef.current));
      })
      .catch((e: Error) => setError(e.message));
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
  }, [project !== null && image !== null]);

  useEffect(() => {
    if (image) setView(fitView(size.w, size.h, image.width, image.height));
  }, [image, size.w, size.h]);

  // New boxes "lock on": they snap in from a larger, faint outline.
  const seen = useRef<Set<number>>(new Set());
  useEffect(() => {
    seen.current = new Set();
  }, [imageId]);
  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    for (const a of annotations) {
      if (seen.current.has(a.id)) continue;
      seen.current.add(a.id);
      const node = rects.current.get(a.id);
      if (!node || reduce) continue;
      const { x, y, w, h } = a.bbox;
      const grow = 0.06;
      node.setAttrs({ opacity: 0, x: x - w * grow, y: y - h * grow, width: w * (1 + 2 * grow), height: h * (1 + 2 * grow) });
      new Konva.Tween({ node, duration: 0.35, opacity: 1, x, y, width: w, height: h, easing: Konva.Easings.EaseOut }).play();
    }
  }, [annotations, visible]);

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
      let after: Annotation[];
      if (target?.status === "proposed") {
        const updated = await api.updateAnnotation(id, { status: "rejected" });
        replace(updated);
        after = annotations.map((x) => (x.id === id ? updated : x));
      } else {
        await api.deleteAnnotation(id);
        setAnnotations((a) => a.filter((x) => x.id !== id));
        after = annotations.filter((x) => x.id !== id);
      }
      // Keep the review loop going: the next waiting suggestion (best score first) is selected.
      setSelected(target?.status === "proposed" ? nextToReview(after, minScoreRef.current, id) : null);
    },
    [annotations, replace],
  );

  const accept = useCallback(
    async (id: number) => {
      const wasProposed = annotations.find((x) => x.id === id)?.status === "proposed";
      const updated = await api.updateAnnotation(id, { status: "accepted" });
      replace(updated);
      if (wasProposed) {
        setSelected(nextToReview(annotations.map((x) => (x.id === id ? updated : x)), minScoreRef.current, id));
      }
    },
    [annotations, replace],
  );

  // Accepts every suggestion that is shown (at or above the minimum score); hidden ones stay untouched.
  const acceptAll = useCallback(async () => {
    const todo = annotations.filter((a) => a.status === "proposed" && isShown(a, minScoreRef.current));
    for (const a of todo) replace(await api.updateAnnotation(a.id, { status: "accepted" }));
    setSelected(null);
  }, [annotations, replace]);

  const changeMinScore = (v: number) => {
    const c = clampScore(v);
    minScoreRef.current = c;
    setMinScore(c);
    saveMinScore(c);
    setSelected(null);
  };

  const suggest = async () => {
    setSuggesting(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.suggest(imageId, 0.1, model);
      const list = await api.listAnnotations(imageId);
      setAnnotations(list);
      setSelected(nextToReview(list, minScoreRef.current));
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
        else void acceptAll();
      } else if (e.key === "Escape") {
        setSelected(null);
        setDraft(null);
        dragStart.current = null;
      } else if (e.key === "b") setPointMode((m) => !m);
      else if (e.key === "n") void goReview();
      else if (e.key === "ArrowRight" || e.key === "d") go(1);
      else if (e.key === "ArrowLeft" || e.key === "a") go(-1);
      else if (/^[1-9]$/.test(e.key)) {
        const c = project?.classes[Number(e.key) - 1];
        if (c) void changeClass(c.id);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected, project, go, goReview, remove, changeClass, accept, acceptAll]);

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
    if (pt && activeClass !== null) {
      dragStart.current = pt;
      clickAt.current = pt;
    }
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

  // Click-to-box: a click (no drag) on an object asks the model for a tight box around it.
  const pointToBox = async (at: { x: number; y: number }) => {
    if (activeClass === null || !image) return;
    setPointing(true);
    setError(null);
    setNotice("Finding the object… (the first click on an image takes a few seconds)");
    try {
      const found = await api.pointBox(imageId, at.x, at.y);
      const box = clampBox(found.bbox, image.width, image.height, 1);
      if (!box) {
        setNotice("No object found there. Click on the object, or drag to draw a box.");
        return;
      }
      const created = await api.createAnnotation(imageId, { class_id: activeClass, bbox: box });
      setAnnotations((a) => [...a, created]);
      setSelected(created.id);
      setNotice(null);
    } catch (err) {
      setNotice(null);
      setError((err as Error).message);
    } finally {
      setPointing(false);
    }
  };

  const onMouseUp = async () => {
    panning.current = null;
    const box = draft;
    const click = clickAt.current;
    clickAt.current = null;
    dragStart.current = null;
    setDraft(null);
    if (!image || activeClass === null) return;
    const clamped = box ? clampBox(box, image.width, image.height, 4 / view.scale) : null;
    if (!clamped) {
      if (pointMode && click && !pointing) await pointToBox(click);
      return;
    }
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

  const waiting = annotations.filter((a) => a.status === "proposed").length;
  const settled = annotations.filter((a) => a.status === "accepted" || a.status === "auto_accepted").length;

  return (
    <div className="editor">
      <header className="editor-bar">
        <span className="crumbs">
          <Link to={`/projects/${projectId}`}>{project.name}</Link>
          <span className="sep">/</span>
          <span className="here num">{image.filename}</span>
          <span className="num">
            {index + 1} of {images.length}
          </span>
        </span>
        <span className="spacer" />
        <ModelSelect value={model} onChange={setModel} disabled={suggesting} />
        <button
          className={pointMode ? "on" : ""}
          onClick={() => setPointMode((m) => !m)}
          title="Click an object to get a box around it (B). Dragging still draws a box."
          aria-pressed={pointMode}
        >
          Click to box
        </button>
        <button className="primary" onClick={() => void suggest()} disabled={suggesting}>
          {suggesting ? "Detecting…" : "Suggest boxes"}
        </button>
        <label className="score-ctl" title="Suggestions scoring below this value are hidden">
          Min score
          <input
            type="range"
            min={0}
            max={0.9}
            step={0.05}
            value={minScore}
            onChange={(e) => changeMinScore(Number(e.target.value))}
          />
          <span className="num">
            {Math.round(minScore * 100)}%{hiddenCount > 0 ? ` (${hiddenCount} hidden)` : ""}
          </span>
        </label>
        {proposedCount > 0 && (
          <button onClick={() => void acceptAll()} title="Accept every shown suggestion (Enter when nothing is selected)">
            Accept all ({proposedCount})
          </button>
        )}
        <button onClick={() => void goReview()} title="Jump to the next image with suggestions (N)">
          Next to review →
        </button>
        <button onClick={() => go(-1)} disabled={index <= 0}>
          ← Prev
        </button>
        <button onClick={() => go(1)} disabled={index >= images.length - 1}>
          Next →
        </button>
              </header>
      <div className="editor-body">
        <aside className="rail left">
          <h4>Labels</h4>
          {project.classes.length === 0 && <p className="muted">Add labels on the project page first.</p>}
          <ul className="class-list">
            {project.classes.map((c, i) => (
              <li key={c.id}>
                <button className={c.id === activeClass ? "class-btn active" : "class-btn"} onClick={() => void changeClass(c.id)}>
                  {i < 9 && <kbd>{i + 1}</kbd>}
                  <span className="swatch" style={{ background: c.color }} />
                  {c.name}
                </button>
              </li>
            ))}
          </ul>
          <p className="hint">
            <kbd>Enter</kbd> accept · <kbd>Del</kbd> reject<br />
            <kbd>1</kbd>–<kbd>9</kbd> label · <kbd>N</kbd> next to review<br />
            <kbd>A</kbd> <kbd>D</kbd> previous / next image<br />
            <kbd>B</kbd> click-to-box on / off<br />
            Drag to draw · wheel to zoom · shift-drag to pan
          </p>
        </aside>
        <div className="stage-wrap" ref={wrap} onContextMenu={(e) => e.preventDefault()}>
          {(suggesting || pointing) && <div className="scan" />}
          {notice && <div className="notice">{notice}</div>}
          {error && <div className="notice error">{error}</div>}
          <div className="zoom-ctl">
            <button onClick={() => setView(fitView(size.w, size.h, image.width, image.height))}>Fit to window</button>
          </div>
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
            style={{ cursor: activeClass === null ? "default" : pointMode ? "cell" : "crosshair" }}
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
        <aside className="rail right">
          <h4>
            Boxes <span className="num muted">{visible.length}</span>
          </h4>
          <div className="progress-strip" title={`${settled} settled, ${waiting} waiting`}>
            {annotations.filter((a) => a.status !== "rejected").map((a) => (
              <i key={a.id} className={a.status === "proposed" ? "todo" : "done"} />
            ))}
          </div>
          {visible.length === 0 && <p className="muted">No boxes yet. Draw one, or press Suggest boxes.</p>}
          <ul className="box-list">
            {visible.map((a, i) => (
              <li key={a.id} style={{ animationDelay: `${Math.min(i, 12) * 25}ms` }}>
                <button className={a.id === selected ? "box-btn active" : "box-btn"} onClick={() => setSelected(a.id)}>
                  <span className="box-top">
                    <span className="swatch" style={{ background: colorOf(a.class_id) }} />
                    <span className="nm">{nameOf(a.class_id)}</span>
                    {a.status === "proposed" && a.score !== null && <span className="conf">{Math.round(a.score * 100)}%</span>}
                    {a.status !== "proposed" && <span className="conf">{a.status === "auto_accepted" ? "auto" : "set"}</span>}
                  </span>
                  {a.status === "proposed" && a.score !== null && (
                    <span className="confbar">
                      <i className={a.score >= 0.5 ? "hi" : ""} style={{ width: `${Math.round(a.score * 100)}%` }} />
                    </span>
                  )}
                </button>
                <span className="box-act">
                  {a.status === "proposed" && (
                    <button className="ok" aria-label="Accept box" onClick={() => void accept(a.id)}>
                      ✓
                    </button>
                  )}
                  <button className="no" aria-label="Delete box" onClick={() => void remove(a.id)}>
                    ×
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}

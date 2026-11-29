import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Image as KImage, Layer, Rect, Stage, Text, Transformer } from "react-konva";
import Konva from "konva";
import { api } from "../api/client";
import type { Annotation, AnnotationStatus, Box, ImageItem, Project } from "../api/types";
import ModelSelect, { loadChoice, type ModelChoice } from "../components/ModelSelect";
import { History } from "../lib/history";
import { boxFromPoints, clampBox, fitView, zoomAt, type View } from "../lib/geometry";
import { CONFIDENT_CUTOFF, clampScore, confident, isShown, loadMinScore, nextToReview, saveMinScore } from "../lib/review";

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
  const hist = useRef(new History());
  const idMap = useRef(new Map<number, number>());
  const annRef = useRef<Annotation[]>([]);
  const [, setTick] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const [showKeys, setShowKeys] = useState(false);
  const [showAdjust, setShowAdjust] = useState(false);
  const [adjust, setAdjust] = useState({ brightness: 100, contrast: 100, fill: 22 });
  const imageLayer = useRef<Konva.Layer>(null);

  const wrap = useRef<HTMLDivElement>(null);
  const rects = useRef<Map<number, Konva.Rect>>(new Map());
  const transformer = useRef<Konva.Transformer>(null);
  const dragStart = useRef<{ x: number; y: number } | null>(null);
  const clickAt = useRef<{ x: number; y: number } | null>(null);
  const panning = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  annRef.current = annotations;
  const bump = () => setTick((t) => t + 1);
  // A box that was deleted and brought back gets a new id; older history entries follow the mapping.
  const rid = (id: number) => {
    while (idMap.current.has(id)) id = idMap.current.get(id)!;
    return id;
  };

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
    hist.current.clear();
    idMap.current.clear();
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

  // Brightness and contrast change only the picture, never the box colours.
  useEffect(() => {
    const el = imageLayer.current?.getNativeCanvasElement();
    if (el) el.style.filter = `brightness(${adjust.brightness}%) contrast(${adjust.contrast}%)`;
  }, [adjust.brightness, adjust.contrast, bitmap]);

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

  // Every change to a box goes through here so it can be undone and redone.
  const patch = useCallback(
    async (id: number, body: { class_id?: number; bbox?: Box; status?: AnnotationStatus }, label: string) => {
      const before = annRef.current.find((x) => x.id === id);
      const updated = await api.updateAnnotation(id, body);
      replace(updated);
      if (before) {
        const prev: typeof body = {};
        if (body.class_id !== undefined) prev.class_id = before.class_id;
        if (body.bbox !== undefined) prev.bbox = before.bbox;
        if (body.status !== undefined) prev.status = before.status;
        hist.current.push({
          label,
          undo: async () => replace(await api.updateAnnotation(rid(id), prev)),
          redo: async () => replace(await api.updateAnnotation(rid(id), body)),
        });
        bump();
      }
      return updated;
    },
    [replace],
  );

  const addBox = useCallback(
    async (classId: number, box: Box) => {
      const created = await api.createAnnotation(imageId, { class_id: classId, bbox: box });
      setAnnotations((a) => [...a, created]);
      setSelected(created.id);
      const first = created.id;
      hist.current.push({
        label: "Add box",
        undo: async () => {
          const id = rid(first);
          await api.deleteAnnotation(id);
          setAnnotations((a) => a.filter((x) => x.id !== id));
          setSelected(null);
        },
        redo: async () => {
          const again = await api.createAnnotation(imageId, { class_id: classId, bbox: box });
          idMap.current.set(rid(first), again.id);
          setAnnotations((a) => [...a, again]);
          setSelected(again.id);
        },
      });
      bump();
    },
    [imageId],
  );

  const undo = useCallback(async () => {
    try {
      const done = await hist.current.undo();
      setNotice(done ? `Undid: ${done}` : "Nothing to undo.");
    } catch (e) {
      setError((e as Error).message);
    }
    bump();
  }, []);

  const redo = useCallback(async () => {
    try {
      const done = await hist.current.redo();
      setNotice(done ? `Redid: ${done}` : "Nothing to redo.");
    } catch (e) {
      setError((e as Error).message);
    }
    bump();
  }, []);

  // Deleting a model proposal rejects it (kept for quality statistics); anything else is deleted.
  const remove = useCallback(
    async (id: number) => {
      const target = annotations.find((x) => x.id === id);
      let after: Annotation[];
      if (target?.status === "proposed") {
        const updated = await patch(id, { status: "rejected" }, "Reject suggestion");
        after = annotations.map((x) => (x.id === id ? updated : x));
      } else {
        await api.deleteAnnotation(id);
        setAnnotations((a) => a.filter((x) => x.id !== id));
        after = annotations.filter((x) => x.id !== id);
        if (target) {
          const first = id;
          hist.current.push({
            label: "Delete box",
            undo: async () => {
              const back = await api.createAnnotation(imageId, { class_id: target.class_id, bbox: target.bbox });
              idMap.current.set(rid(first), back.id);
              setAnnotations((a) => [...a, back]);
              setSelected(back.id);
            },
            redo: async () => {
              const gone = rid(first);
              await api.deleteAnnotation(gone);
              setAnnotations((a) => a.filter((x) => x.id !== gone));
              setSelected(null);
            },
          });
          bump();
        }
      }
      // Keep the review loop going: the next waiting suggestion (best score first) is selected.
      setSelected(target?.status === "proposed" ? nextToReview(after, minScoreRef.current, id) : null);
    },
    [annotations, patch, imageId],
  );

  const accept = useCallback(
    async (id: number) => {
      const wasProposed = annotations.find((x) => x.id === id)?.status === "proposed";
      const updated = await patch(id, { status: "accepted" }, "Accept box");
      if (wasProposed) {
        setSelected(nextToReview(annotations.map((x) => (x.id === id ? updated : x)), minScoreRef.current, id));
      }
    },
    [annotations, patch],
  );

  // Accepts every suggestion that is shown (at or above the minimum score); hidden ones stay untouched.
  const acceptMany = useCallback(async (todo: Annotation[]) => {
    const done: number[] = [];
    for (const a of todo) {
      replace(await api.updateAnnotation(a.id, { status: "accepted" }));
      done.push(a.id);
    }
    if (done.length > 0) {
      hist.current.push({
        label: done.length === 1 ? "Accept suggestion" : `Accept ${done.length} suggestions`,
        undo: async () => {
          for (const id of done) replace(await api.updateAnnotation(rid(id), { status: "proposed" }));
        },
        redo: async () => {
          for (const id of done) replace(await api.updateAnnotation(rid(id), { status: "accepted" }));
        },
      });
      bump();
    }
    setSelected(null);
  }, [replace]);

  const acceptAll = useCallback(
    () => acceptMany(annotations.filter((a) => a.status === "proposed" && isShown(a, minScoreRef.current))),
    [annotations, acceptMany],
  );
  const confidentNow = useMemo(() => confident(annotations, minScore, CONFIDENT_CUTOFF), [annotations, minScore]);
  const acceptConfident = useCallback(() => acceptMany(confidentNow), [confidentNow, acceptMany]);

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
        await patch(selected, { class_id: classId, ...(wasProposed ? { status: "accepted" as const } : {}) }, "Change label");
      }
    },
    [selected, annotations, patch],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "INPUT") return;
      if (e.ctrlKey || e.metaKey) {
        const k = e.key.toLowerCase();
        if (k === "z" && !e.shiftKey) {
          e.preventDefault();
          void undo();
        } else if (k === "y" || (k === "z" && e.shiftKey)) {
          e.preventDefault();
          void redo();
        }
        return;
      }
      if (e.key === "Delete" || e.key === "Backspace") {
        if (selected !== null) void remove(selected);
      } else if (e.key === "Enter") {
        if (selected !== null) void accept(selected);
        else void acceptAll();
      } else if (e.key === "?") {
        setShowKeys((v) => !v);
      } else if (e.key === "Escape") {
        setShowKeys(false);
        setShowAdjust(false);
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
  }, [selected, project, go, goReview, remove, changeClass, accept, acceptAll, undo, redo]);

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
      await addBox(activeClass, box);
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
      await addBox(activeClass, clamped);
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
      await patch(a.id, { bbox: box, ...(a.status === "proposed" ? { status: "accepted" as const } : {}) }, "Move or resize box");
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
        <button onClick={() => void undo()} disabled={!hist.current.canUndo} title={hist.current.nextUndo ? `Undo: ${hist.current.nextUndo} (Ctrl+Z)` : "Nothing to undo"}>
          Undo
        </button>
        <button onClick={() => void redo()} disabled={!hist.current.canRedo} title={hist.current.nextRedo ? `Redo: ${hist.current.nextRedo} (Ctrl+Y)` : "Nothing to redo"}>
          Redo
        </button>
        {confidentNow.length > 0 && (
          <button className="confident" onClick={() => void acceptConfident()} title={`Accept the ${confidentNow.length} suggestion(s) scoring ${Math.round(CONFIDENT_CUTOFF * 100)}% or more`}>
            Accept ≥{Math.round(CONFIDENT_CUTOFF * 100)}% ({confidentNow.length})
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
          <div className="toolstrip" role="toolbar" aria-label="Tools">
            <button className={!pointMode ? "tool on" : "tool"} onClick={() => setPointMode(false)} title="Draw boxes by dragging" aria-pressed={!pointMode}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="4" y="4" width="16" height="16" rx="2" strokeDasharray="3 3" /><circle cx="4" cy="4" r="1.6" fill="currentColor" /><circle cx="20" cy="20" r="1.6" fill="currentColor" /></svg>
            </button>
            <button className={pointMode ? "tool on" : "tool"} onClick={() => setPointMode(true)} title="Click to box (B)" aria-pressed={pointMode}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z" /></svg>
            </button>
            <button className="tool" onClick={() => void undo()} disabled={!hist.current.canUndo} title="Undo (Ctrl+Z)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 7v6h6" /><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13" /></svg>
            </button>
            <button className="tool" onClick={() => void redo()} disabled={!hist.current.canRedo} title="Redo (Ctrl+Y)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 7v6h-6" /><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3l3 2.7" /></svg>
            </button>
            <button className={showAdjust ? "tool on" : "tool"} onClick={() => setShowAdjust((v) => !v)} title="Brightness, contrast and box fill" aria-pressed={showAdjust}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="4" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2" /></svg>
            </button>
            <button className="tool" onClick={() => setShowKeys(true)} title="Keyboard shortcuts (?)">
              <span className="q">?</span>
            </button>
          </div>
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
            <kbd>Ctrl</kbd>+<kbd>Z</kbd> undo · <kbd>Ctrl</kbd>+<kbd>Y</kbd> redo<br />
            Drag to draw · wheel to zoom · shift-drag to pan
          </p>
        </aside>
        <div className="stage-wrap" ref={wrap} onContextMenu={(e) => e.preventDefault()}>
          {(suggesting || pointing) && <div className="scan" />}
          {!bitmap && <div className="loading-img">Loading image…</div>}
          {hover !== null && (() => {
            const a = annotations.find((x) => x.id === hover);
            if (!a) return null;
            return (
              <div className="tip">
                <span className="swatch" style={{ background: colorOf(a.class_id) }} />
                <b>{nameOf(a.class_id)}</b>
                <span>{a.status === "proposed" ? "suggestion" : a.status === "auto_accepted" ? "auto-accepted" : a.status}</span>
                <span>{a.source === "model" ? (a.model_name ?? "model") : "drawn by hand"}</span>
                {a.score !== null && <span className="num">{Math.round(a.score * 100)}%</span>}
                <span className="num">{Math.round(a.bbox.w)} × {Math.round(a.bbox.h)} px</span>
              </div>
            );
          })()}
          {showAdjust && (
            <div className="adjust">
              <div className="adjust-head">
                <b>Canvas display</b>
                <button className="ghost" onClick={() => setAdjust({ brightness: 100, contrast: 100, fill: 22 })}>
                  Reset
                </button>
              </div>
              {(
                [
                  ["Brightness", "brightness", 50, 175],
                  ["Contrast", "contrast", 50, 175],
                  ["Box fill", "fill", 0, 60],
                ] as const
              ).map(([label, key, min, max]) => (
                <label key={key}>
                  <span>
                    {label} <span className="num">{adjust[key]}%</span>
                  </span>
                  <input type="range" min={min} max={max} value={adjust[key]} onChange={(e) => setAdjust((a) => ({ ...a, [key]: Number(e.target.value) }))} />
                </label>
              ))}
            </div>
          )}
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
            <Layer ref={imageLayer} listening={false}>
              {bitmap && <KImage image={bitmap} width={image.width} height={image.height} />}
            </Layer>
            <Layer>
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
                  fill={colorOf(a.class_id) + Math.round((adjust.fill + (a.id === selected ? 12 : 0)) * 2.55).toString(16).padStart(2, "0")}
                  dash={a.status === "proposed" ? [6 / view.scale, 4 / view.scale] : undefined}
                  draggable
                  onMouseEnter={() => setHover(a.id)}
                  onMouseLeave={() => setHover((h) => (h === a.id ? null : h))}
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
      <nav className="filmstrip" aria-label="Images in this project">
        {images.map((im) => (
          <Link
            key={im.id}
            to={`/projects/${projectId}/images/${im.id}`}
            className={im.id === imageId ? "film current" : "film"}
            title={im.filename}
            ref={(n) => {
              if (n && im.id === imageId) n.scrollIntoView({ block: "nearest", inline: "center" });
            }}
          >
            <img src={api.thumbnailUrl(im.id)} alt={im.filename} loading="lazy" />
          </Link>
        ))}
      </nav>
      {showKeys && (
        <div className="modal-back" onClick={() => setShowKeys(false)}>
          <div className="modal" role="dialog" aria-label="Keyboard shortcuts" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h3>Keyboard shortcuts</h3>
              <button className="ghost" onClick={() => setShowKeys(false)} aria-label="Close">
                ×
              </button>
            </div>
            <dl className="keys-grid">
              {[
                ["Draw a box", "drag"],
                ["Click to box on / off", "B"],
                ["Set the label", "1 to 9"],
                ["Accept the selected box", "Enter"],
                ["Reject or delete", "Delete"],
                ["Next image with suggestions", "N"],
                ["Previous / next image", "A  D"],
                ["Undo / redo", "Ctrl+Z  Ctrl+Y"],
                ["Zoom", "mouse wheel"],
                ["Pan", "Shift + drag"],
                ["Deselect, close panels", "Esc"],
                ["Show this list", "?"],
              ].map(([what, keys]) => (
                <div key={what}>
                  <dt>{what}</dt>
                  <dd>
                    {keys.split("  ").map((k) => (
                      <kbd key={k}>{k}</kbd>
                    ))}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}

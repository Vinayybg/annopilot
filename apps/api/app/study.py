"""User study: how much time does model assistance save, and at what label quality?

Design. Every participant labels two batches of images, one without suggestions ("manual") and
one with model suggestions ("assisted"), working alone. The two batches (A and B) are the same
for all participants, and the order and the batch-to-condition assignment rotate over every
group of four participants, so image difficulty and learning effects cancel out in the
comparison. Time comes from the append-only event log; quality is measured against the
reference labels of the source project.

    docker compose exec api python -m app.study setup --source 2 --participants 4
    docker compose exec api python -m app.study analyze

`setup` creates the study projects (`study-P1-first`, `study-P1-second`, ..., `study-practice`).
`analyze` reads the finished projects and writes /reports/study_results.md and .json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.conformal import IOU_THRESHOLD, Item, iou
from app.models import Annotation, AnnotationEvent, Image, LabelClass, Project

PAUSE_LIMIT = 90.0  # a gap longer than this (seconds) is treated as a break and not counted
PRACTICE_IMAGES = 3

# (batch, condition) for the first and the second project of participant 1, 2, 3, 4, then repeat
ROTATION = (
    (("A", "manual"), ("B", "assisted")),
    (("A", "assisted"), ("B", "manual")),
    (("B", "manual"), ("A", "assisted")),
    (("B", "assisted"), ("A", "manual")),
)


# ---------------------------------------------------------------- pure helpers


def plan(n_participants: int) -> list[dict]:
    """Counterbalanced plan: who labels which batch, in which condition, in which order."""
    rows = []
    for i in range(n_participants):
        steps = ROTATION[i % len(ROTATION)]
        rows.append(
            {
                "participant": f"P{i + 1}",
                "steps": [
                    {
                        "position": pos + 1,
                        "name": f"study-P{i + 1}-{'first' if pos == 0 else 'second'}",
                        "batch": batch,
                        "condition": condition,
                    }
                    for pos, (batch, condition) in enumerate(steps)
                ],
            }
        )
    return rows


def pick_batches(
    candidates: list[tuple[int, int]], size: int, seed: int, practice: int = PRACTICE_IMAGES
) -> dict[str, list[int]]:
    """Choose batches A and B (same size, similar difficulty) plus practice images.

    `candidates` are (image_id, number_of_reference_boxes). A random sample is sorted by
    object count and split pairwise, so both batches get a similar mix of easy and hard images.
    """
    need = 2 * size + practice
    if len(candidates) < need:
        raise ValueError(
            f"Need at least {need} images with reference boxes, found {len(candidates)}"
        )
    rng = random.Random(seed)
    sample = rng.sample(sorted(candidates), need)
    practice_ids = [i for i, _ in sample[:practice]]
    rest = sorted(sample[practice:], key=lambda c: (c[1], rng.random()))
    a: list[int] = []
    b: list[int] = []
    for k in range(0, len(rest), 2):
        pair = [rest[k][0], rest[k + 1][0]]
        rng.shuffle(pair)
        a.append(pair[0])
        b.append(pair[1])
    rng.shuffle(a)
    rng.shuffle(b)
    return {"A": a, "B": b, "practice": practice_ids}


def _aware(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def time_stats(stamps: list[datetime], pause_limit: float = PAUSE_LIMIT) -> dict:
    """Working time from event timestamps: the sum of gaps, without gaps that look like breaks."""
    ts = sorted(_aware(t) for t in stamps)
    gaps = [(b - a).total_seconds() for a, b in zip(ts, ts[1:], strict=False)]
    kept = [g for g in gaps if g <= pause_limit]
    return {
        "events": len(ts),
        "active_seconds": round(sum(kept), 1),
        "span_seconds": round((ts[-1] - ts[0]).total_seconds(), 1) if ts else 0.0,
        "breaks_excluded": len(gaps) - len(kept),
    }


def score_boxes(final: list[Item], reference: list[Item]) -> dict:
    """Quality of the final boxes: a box is right if it has the class of a not yet matched
    reference box and overlaps it with IoU >= 0.5 (best overlap first)."""
    taken: set[int] = set()
    ious: list[float] = []
    tp = 0
    for box in final:
        best, best_iou = None, IOU_THRESHOLD
        for g, ref in enumerate(reference):
            if g in taken or ref.cls != box.cls:
                continue
            v = iou(box, ref)
            if v >= best_iou:
                best, best_iou = g, v
        if best is not None:
            taken.add(best)
            ious.append(best_iou)
            tp += 1
    fp = len(final) - tp
    fn = len(reference) - tp
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "mean_iou": sum(ious) / len(ious) if ious else None,
    }


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f1}


def aggregate(rows: list[dict]) -> dict:
    """Compare the two conditions. `rows` are the per-project results of `analyze`."""
    out: dict = {"conditions": {}}
    for cond in ("manual", "assisted"):
        rs = [r for r in rows if r["condition"] == cond]
        images = sum(r["images"] for r in rs)
        seconds = sum(r["active_seconds"] for r in rs)
        tp, fp, fn = (sum(r[k] for r in rs) for k in ("tp", "fp", "fn"))
        out["conditions"][cond] = {
            "projects": len(rs),
            "images": images,
            "active_seconds": round(seconds, 1),
            "seconds_per_image": round(seconds / images, 2) if images else None,
            **_prf(tp, fp, fn),
        }
    m, a = out["conditions"]["manual"], out["conditions"]["assisted"]
    if m["seconds_per_image"] and a["seconds_per_image"]:
        out["time_saved_share"] = round(1 - a["seconds_per_image"] / m["seconds_per_image"], 4)
    else:
        out["time_saved_share"] = None
    by_person: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_person.setdefault(r["participant"], {})[r["condition"]] = r
    diffs = []
    for person, d in sorted(by_person.items()):
        if "manual" in d and "assisted" in d and d["manual"]["images"] and d["assisted"]["images"]:
            mm = d["manual"]["active_seconds"] / d["manual"]["images"]
            aa = d["assisted"]["active_seconds"] / d["assisted"]["images"]
            if mm <= 0:
                continue
            diffs.append(
                {"participant": person, "manual": mm, "assisted": aa, "saved": 1 - aa / mm}
            )
    out["per_participant"] = diffs
    out["participants_faster_assisted"] = sum(1 for d in diffs if d["saved"] > 0)
    return out


# ---------------------------------------------------------------- database: setup


def _copy_image(db: Session, storage, src: Image, project_id: int) -> Image:
    data = storage.image_path(src.project_id, src.sha256, src.ext).read_bytes()
    storage.write(storage.image_path(project_id, src.sha256, src.ext), data)
    thumb = storage.thumb_path(src.project_id, src.sha256)
    if thumb.exists():
        storage.write(storage.thumb_path(project_id, src.sha256), thumb.read_bytes())
    image = Image(
        project_id=project_id,
        filename=src.filename,
        sha256=src.sha256,
        ext=src.ext,
        width=src.width,
        height=src.height,
        size_bytes=src.size_bytes,
        split=None,
    )
    db.add(image)
    db.flush()
    return image


def _make_project(db: Session, name: str, meta: dict, source: Project) -> Project:
    project = Project(name=name, description="study " + json.dumps(meta))
    db.add(project)
    db.flush()
    for c in source.classes:
        db.add(LabelClass(project_id=project.id, name=c.name, color=c.color, position=c.position))
    db.flush()
    return project


def setup(db: Session, storage, model, source_id: int, n_participants: int, size: int, seed: int):
    """Create the study projects. Returns the plan with project ids."""
    from app.routers.model import suggest

    source = db.get(Project, source_id)
    if source is None:
        raise SystemExit(f"Project {source_id} does not exist")
    taken = {n for n in db.scalars(select(Project.name)) if n.startswith("study-")}
    if taken:
        raise SystemExit(
            "Study projects already exist (" + ", ".join(sorted(taken)[:3]) + ", ...). "
            "Delete them in the app first if you want to set the study up again."
        )
    info = model.info()
    if not info.loaded:
        raise SystemExit("The model is not loaded yet. Wait a minute and run this again.")

    counts = dict(
        db.execute(
            select(Annotation.image_id, func.count())
            .where(Annotation.source == "manual", Annotation.status == "accepted")
            .group_by(Annotation.image_id)
        ).all()
    )
    candidates = [
        (i.id, counts[i.id])
        for i in db.scalars(
            select(Image).where(Image.project_id == source_id, Image.split == "test")
        )
        if counts.get(i.id)
    ]
    picks = pick_batches(candidates, size, seed)
    src_images = {i.id: i for i in db.scalars(select(Image).where(Image.project_id == source_id))}

    def fill(project: Project, image_ids: list[int], assisted: bool) -> int:
        unmapped = 0
        for iid in image_ids:
            image = _copy_image(db, storage, src_images[iid], project.id)
            if assisted:
                unmapped += sum(suggest(image.id, db, storage, model).unmapped.values())
        db.commit()
        return unmapped

    unmapped = 0
    practice = _make_project(db, "study-practice", {"role": "practice"}, source)
    unmapped += fill(practice, picks["practice"], assisted=True)
    result = plan(n_participants)
    for person in result:
        for step in person["steps"]:
            meta = {
                "participant": person["participant"],
                "condition": step["condition"],
                "batch": step["batch"],
                "position": step["position"],
                "source_project": source_id,
            }
            project = _make_project(db, step["name"], meta, source)
            unmapped += fill(project, picks[step["batch"]], step["condition"] == "assisted")
            step["project_id"] = project.id
    return {"seed": seed, "size": size, "batches": picks, "plan": result, "unmapped": unmapped}


# ---------------------------------------------------------------- database: analysis


def _meta(project: Project) -> dict | None:
    if not project.name.startswith("study-") or not project.description.startswith("study "):
        return None
    meta = json.loads(project.description[len("study ") :])
    return meta if "condition" in meta else None


def _setup_event(e: AnnotationEvent) -> bool:
    """Suggestions created while the study was prepared are not the participant's work."""
    after = (e.data or {}).get("after") or {}
    return e.action == "create" and after.get("source") == "model"


def analyze_project(db: Session, project: Project, meta: dict) -> dict:
    names = {c.id: c.name.lower() for c in project.classes}
    events = [
        e
        for e in db.scalars(
            select(AnnotationEvent)
            .where(AnnotationEvent.project_id == project.id)
            .order_by(AnnotationEvent.id)
        )
        if not _setup_event(e)
    ]
    stats = time_stats([e.created_at for e in events])
    images = list(db.scalars(select(Image).where(Image.project_id == project.id)))
    reference_by_sha: dict[str, list[Item]] = {}
    for src in db.scalars(
        select(Image).where(
            Image.project_id == meta["source_project"], Image.sha256.in_([i.sha256 for i in images])
        )
    ):
        src_names = {c.id: c.name.lower() for c in db.get(Project, src.project_id).classes}
        reference_by_sha[src.sha256] = [
            Item(src_names[a.class_id], a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h)
            for a in db.scalars(
                select(Annotation).where(
                    Annotation.image_id == src.id,
                    Annotation.source == "manual",
                    Annotation.status == "accepted",
                )
            )
        ]
    tp = fp = fn = boxes = unfinished = 0
    ious: list[float] = []
    for image in images:
        final = [
            Item(names[a.class_id], a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h)
            for a in db.scalars(
                select(Annotation).where(
                    Annotation.image_id == image.id,
                    Annotation.status.in_(("accepted", "auto_accepted")),
                )
            )
        ]
        pending = db.scalar(
            select(func.count())
            .select_from(Annotation)
            .where(Annotation.image_id == image.id, Annotation.status == "proposed")
        )
        unfinished += 1 if pending else 0
        s = score_boxes(final, reference_by_sha.get(image.sha256, []))
        tp, fp, fn, boxes = tp + s["tp"], fp + s["fp"], fn + s["fn"], boxes + len(final)
        if s["mean_iou"] is not None:
            ious.extend([s["mean_iou"]] * s["tp"])
    model_boxes_in_manual = 0
    if meta["condition"] == "manual":
        model_boxes_in_manual = (
            db.scalar(
                select(func.count())
                .select_from(Annotation)
                .join(Image, Image.id == Annotation.image_id)
                .where(Image.project_id == project.id, Annotation.source == "model")
            )
            or 0
        )
    return {
        "project": project.name,
        "participant": meta["participant"],
        "condition": meta["condition"],
        "batch": meta["batch"],
        "position": meta["position"],
        "images": len(images),
        "boxes": boxes,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "mean_iou": sum(ious) / len(ious) if ious else None,
        "images_with_unreviewed_suggestions": unfinished,
        "model_boxes_in_manual_project": model_boxes_in_manual,
        **stats,
        **_prf(tp, fp, fn),
    }


def analyze(db: Session) -> dict:
    rows = []
    for project in db.scalars(select(Project).order_by(Project.id)):
        meta = _meta(project)
        if meta is None:
            continue
        row = analyze_project(db, project, meta)
        if row["events"] == 0:  # not worked on yet
            continue
        rows.append(row)
    return {"rows": rows, "summary": aggregate(rows), "pause_limit_seconds": PAUSE_LIMIT}


def _pct(v: float | None) -> str:
    return "n/a" if v is None else f"{v * 100:.1f}%"


def _secs(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.1f}"


def to_markdown(result: dict) -> str:
    rows, s = result["rows"], result["summary"]
    lines = [
        "# User study results",
        "",
        f"Time is the sum of the gaps between logged actions; gaps over "
        f"{result['pause_limit_seconds']:.0f} s count as breaks and are left out. "
        "Quality is measured against the reference labels (a box is right if it has the "
        "reference class and IoU >= 0.5).",
        "",
        "## Per project",
        "",
        "| Participant | Order | Batch | Condition | Images | Boxes | Seconds | s/image | "
        "Precision | Recall | F1 | Mean IoU |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda r: (r["participant"], r["position"])):
        spi = r["active_seconds"] / r["images"] if r["images"] else 0.0
        iou_txt = "n/a" if r["mean_iou"] is None else f"{r['mean_iou']:.2f}"
        lines.append(
            f"| {r['participant']} | {r['position']} | {r['batch']} | {r['condition']} | "
            f"{r['images']} | {r['boxes']} | {r['active_seconds']:.0f} | {spi:.1f} | "
            f"{_pct(r['precision'])} | {_pct(r['recall'])} | {_pct(r['f1'])} | {iou_txt} |"
        )
    lines += ["", "## Manual vs assisted", "", "| | Manual | Assisted |", "|---|---|---|"]
    m, a = s["conditions"]["manual"], s["conditions"]["assisted"]
    lines += [
        f"| Projects | {m['projects']} | {a['projects']} |",
        f"| Images | {m['images']} | {a['images']} |",
        f"| Seconds per image | {_secs(m['seconds_per_image'])} | "
        f"{_secs(a['seconds_per_image'])} |",
        f"| Precision | {_pct(m['precision'])} | {_pct(a['precision'])} |",
        f"| Recall | {_pct(m['recall'])} | {_pct(a['recall'])} |",
        f"| F1 | {_pct(m['f1'])} | {_pct(a['f1'])} |",
        "",
        f"**Time saved with assistance: {_pct(s['time_saved_share'])}** (seconds per image, "
        "pooled over all participants).",
        "",
    ]
    if s["per_participant"]:
        lines += [
            f"Faster with assistance: {s['participants_faster_assisted']} of "
            f"{len(s['per_participant'])} participants.",
            "",
            "| Participant | Manual s/image | Assisted s/image | Saved |",
            "|---|---|---|---|",
        ]
        for d in s["per_participant"]:
            lines.append(
                f"| {d['participant']} | {d['manual']:.1f} | {d['assisted']:.1f} | "
                f"{_pct(d['saved'])} |"
            )
        lines.append("")
    problems = [
        r
        for r in rows
        if r["model_boxes_in_manual_project"] or r["images_with_unreviewed_suggestions"]
    ]
    if problems:
        lines += ["## Check these projects", ""]
        for r in problems:
            if r["model_boxes_in_manual_project"]:
                lines.append(f"- {r['project']}: manual batch contains model boxes.")
            if r["images_with_unreviewed_suggestions"]:
                lines.append(
                    f"- {r['project']}: {r['images_with_unreviewed_suggestions']} images still "
                    "have unreviewed suggestions."
                )
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- command line


def main(argv: list[str] | None = None) -> None:
    from app.db import SessionLocal
    from app.model_client import get_model_client
    from app.storage import get_storage

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="create the study projects")
    p.add_argument("--source", type=int, required=True, help="project with reference labels")
    p.add_argument("--participants", type=int, default=4)
    p.add_argument("--size", type=int, default=10, help="images per batch")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", default="/reports")
    q = sub.add_parser("analyze", help="compute the results from the logs")
    q.add_argument("--out", default="/reports")
    args = ap.parse_args(argv)

    with SessionLocal() as db:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        if args.cmd == "setup":
            info = setup(
                db,
                get_storage(),
                get_model_client(),
                args.source,
                args.participants,
                args.size,
                args.seed,
            )
            (out / "study_plan.json").write_text(json.dumps(info, indent=2))
            print(f"Created study-practice and {args.participants * 2} study projects.")
            for person in info["plan"]:
                for st in person["steps"]:
                    print(
                        f"  {person['participant']}  {st['position']}. {st['name']:<18} "
                        f"batch {st['batch']}  {st['condition']}"
                    )
            if info["unmapped"]:
                print(f"Note: {info['unmapped']} model boxes had no matching class.")
            print(f"Plan saved to {out / 'study_plan.json'}")
        else:
            result = analyze(db)
            (out / "study_results.json").write_text(json.dumps(result, indent=2))
            md = to_markdown(result)
            (out / "study_results.md").write_text(md)
            print(md)
            print(f"Saved to {out}")


if __name__ == "__main__":
    sys.exit(main())

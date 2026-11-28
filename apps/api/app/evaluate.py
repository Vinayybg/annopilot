"""Measure how far the detector's scores can be trusted, and what conformal labeling buys.

Run inside the API container against a project that holds ground-truth boxes
(for example one filled by scripts/import_coco.py):

    docker compose exec api python -m app.evaluate --project 2

It runs the detector once on the calibration and test images (cached, so reruns are fast),
then reports, per target error level alpha: how many predictions are auto-accepted, the error
actually achieved among them, and the share of all objects that is covered. It repeats the
experiment over many random calibration/test re-splits, because a single split can be lucky
or unlucky; the guarantee holds on average, not for every single run.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from app.conformal import Item, match_predictions, select_confident
from app.detection_metrics import coco_map, mean_matched_iou
from app.model_choice import ModelChoiceError, choose

ALPHAS = (0.05, 0.10, 0.15, 0.20, 0.30)
FIXED_THRESHOLDS = (0.3, 0.5, 0.7, 0.9)


@dataclass
class ImageData:
    image_id: int
    gts: list[Item]
    preds: list[Item]
    correct: list[bool]


def _flatten(images: list[ImageData]) -> tuple[list[float], list[bool]]:
    scores = [p.score or 0.0 for im in images for p in im.preds]
    correct = [c for im in images for c in im.correct]
    return scores, correct


def _outcome(selected: list[bool], correct: list[bool], n_objects: int) -> dict:
    n_sel = sum(selected)
    n_ok = sum(1 for s, c in zip(selected, correct, strict=True) if s and c)
    return {
        "selected": n_sel,
        "error": (n_sel - n_ok) / n_sel if n_sel else None,
        "objects_covered": n_ok / n_objects if n_objects else 0.0,
    }


def recall_ceiling(images: list[ImageData]) -> float:
    n_gt = sum(len(im.gts) for im in images)
    return sum(sum(im.correct) for im in images) / n_gt if n_gt else 0.0


def fixed_split_report(calib: list[ImageData], test: list[ImageData]) -> dict:
    cs, cc = _flatten(calib)
    ts, tc = _flatten(test)
    n_obj = sum(len(im.gts) for im in test)
    out: dict = {"conformal": {}, "fixed_threshold": {}}
    for alpha in ALPHAS:
        out["conformal"][str(alpha)] = _outcome(select_confident(cs, cc, ts, alpha), tc, n_obj)
    for t in FIXED_THRESHOLDS:
        out["fixed_threshold"][str(t)] = _outcome([s >= t for s in ts], tc, n_obj)
    out["n_predictions"] = len(ts)
    out["n_objects"] = n_obj
    out["correct_share_of_predictions"] = sum(tc) / len(tc) if tc else 0.0
    return out


def detection_report(test: list[ImageData], min_score: float = 0.3) -> dict:
    """Model quality on the test images, independent of conformal labeling."""
    images = [(im.preds, im.gts) for im in test]
    return {"coco": coco_map(images), "box_quality": mean_matched_iou(images, min_score)}


def _quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * (len(ordered) - 1) + 0.5))]


def resplit_report(
    images: list[ImageData], n_calib: int, resplits: int, seed: int = 0
) -> dict[str, dict]:
    rng = random.Random(seed)
    runs: dict[float, list[tuple[float, float]]] = {a: [] for a in ALPHAS}
    pool = list(images)
    for _ in range(resplits):
        rng.shuffle(pool)
        calib, test = pool[:n_calib], pool[n_calib:]
        cs, cc = _flatten(calib)
        ts, tc = _flatten(test)
        n_obj = sum(len(im.gts) for im in test)
        for alpha in ALPHAS:
            o = _outcome(select_confident(cs, cc, ts, alpha), tc, n_obj)
            # A run that selects nothing has error 0 by convention (FDP = 0).
            runs[alpha].append((o["error"] or 0.0, o["objects_covered"]))
    report = {}
    for alpha, vals in runs.items():
        errs = [e for e, _ in vals]
        report[str(alpha)] = {
            "mean_error": sum(errs) / len(errs),
            "p90_error": _quantile(errs, 0.9),
            "share_runs_above_target": sum(1 for e in errs if e > alpha) / len(errs),
            "mean_objects_covered": sum(c for _, c in vals) / len(vals),
        }
    return report


def to_markdown(meta: dict, fixed: dict, resplit: dict, detection: dict | None = None) -> str:
    pct = lambda v: "n/a" if v is None else f"{100 * v:.1f}%"  # noqa: E731
    lines = [
        "# Conformal labeling evaluation",
        "",
        f"- Model: {meta['model']}; prediction threshold {meta['threshold']}",
        f"- Calibration images: {meta['n_calib_images']}, test images: {meta['n_test_images']}",
        f"- Predictions on test: {fixed['n_predictions']}, objects on test: {fixed['n_objects']}",
        f"- Correct share of predictions: {pct(fixed['correct_share_of_predictions'])}; "
        f"objects the detector finds with the right class (IoU >= 0.5): "
        f"{pct(meta['recall_ceiling_test'])} (test), {pct(meta['recall_ceiling_calib'])} (calib)",
        "",
        "## One fixed calibration/test split",
        "",
        "| Target error | Auto-accepted | Achieved error | Objects covered |",
        "|---|---|---|---|",
    ]
    for a, o in fixed["conformal"].items():
        lines.append(
            f"| {pct(float(a))} | {o['selected']} | {pct(o['error'])} | "
            f"{pct(o['objects_covered'])} |"
        )
    lines += [
        "",
        "## Fixed confidence threshold (baseline, no guarantee)",
        "",
        "| Threshold | Auto-accepted | Achieved error | Objects covered |",
        "|---|---|---|---|",
    ]
    for t, o in fixed["fixed_threshold"].items():
        lines.append(f"| {t} | {o['selected']} | {pct(o['error'])} | {pct(o['objects_covered'])} |")
    lines += [
        "",
        f"## {meta['resplits']} random calibration/test re-splits",
        "",
        "| Target error | Mean achieved error | 90th percentile | Runs above target "
        "| Mean objects covered |",
        "|---|---|---|---|---|",
    ]
    for a, o in resplit.items():
        lines.append(
            f"| {pct(float(a))} | {pct(o['mean_error'])} | {pct(o['p90_error'])} | "
            f"{pct(o['share_runs_above_target'])} | {pct(o['mean_objects_covered'])} |"
        )
    if detection:
        c, q = detection["coco"], detection["box_quality"]
        lines += [
            "",
            "## Detection quality on the test images",
            "",
            f"- mAP@[.5:.95]: {c['map']:.3f}; AP50: {c['ap50']:.3f}; AP75: {c['ap75']:.3f} "
            f"({c['n_objects']} objects; COCO protocol, predictions kept at score >= "
            f"{meta['threshold']})",
            f"- Box quality: mean IoU {q['mean_iou']:.3f} over the {q['matched']} predictions "
            f"with score >= {q['min_score']} that match an object (same class, IoU >= 0.5)"
            if q["mean_iou"] is not None
            else "- Box quality: no prediction matched an object",
            "",
            "| Class | AP@[.5:.95] | AP50 |",
            "|---|---|---|",
        ]
        for name, v in c["per_class_map"].items():
            lines.append(f"| {name} | {v:.3f} | {c['per_class_ap50'][name]:.3f} |")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- data loading (I/O) ----


def _load_split(db, project_id: int, split: str):
    from app.models import Annotation, Image, LabelClass

    names = {c.id: c.name.lower() for c in db.scalars(select(LabelClass))}
    out = []
    for image in db.scalars(
        select(Image).where(Image.project_id == project_id, Image.split == split).order_by(Image.id)
    ):
        gts = [
            Item(names[a.class_id], a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h)
            for a in db.scalars(
                select(Annotation).where(
                    Annotation.image_id == image.id,
                    Annotation.source == "manual",
                    Annotation.status == "accepted",
                )
            )
        ]
        out.append((image, gts))
    return out


def _predict_all(
    rows, client, storage, cache_file: Path, threshold: float, label: str, choice=None
):
    cache: dict = {}
    if cache_file.exists():
        cache = json.loads(cache_file.read_text())
        if cache.get("threshold") != threshold:
            cache = {}
    entries: dict = cache.setdefault("images", {})
    cache["threshold"] = threshold
    model_name = cache.get("model")
    todo = [(im, g) for im, g in rows if im.sha256 not in entries]
    start = time.time()
    for k, (image, _) in enumerate(todo, 1):
        path = storage.image_path(image.project_id, image.sha256, image.ext)
        model_name, preds = client.predict(
            image.filename,
            path.read_bytes(),
            threshold,
            choice.model_id if choice else None,
            choice.labels if choice else None,
        )
        entries[image.sha256] = [[p.class_name.lower(), p.score, p.x, p.y, p.w, p.h] for p in preds]
        if k % 10 == 0 or k == len(todo):
            eta = (time.time() - start) / k * (len(todo) - k)
            print(
                f"  {label}: {k}/{len(todo)} predicted, about {eta / 60:.1f} min left", flush=True
            )
            cache["model"] = model_name
            cache_file.write_text(json.dumps(cache))
    cache["model"] = model_name or cache.get("model") or "unknown"
    cache_file.write_text(json.dumps(cache))
    data = []
    for image, gts in rows:
        preds = [Item(c, x, y, w, h, s) for c, s, x, y, w, h in entries[image.sha256]]
        data.append(ImageData(image.id, gts, preds, match_predictions(preds, gts)))
    return data, cache["model"]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--project", type=int, required=True)
    ap.add_argument("--calib-split", default="calib")
    ap.add_argument("--test-split", default="test")
    ap.add_argument("--threshold", type=float, default=0.1)
    ap.add_argument("--resplits", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--model",
        default="specialist",
        choices=["specialist", "generalist", "open-vocab"],
        help="open-vocab: zero-shot, the project's label names are the text prompts",
    )
    ap.add_argument("--out", type=Path, default=Path("/reports"))
    args = ap.parse_args(argv)

    from app.db import SessionLocal
    from app.model_client import get_model_client
    from app.models import LabelClass
    from app.storage import get_storage

    client, storage = get_model_client(), get_storage()
    info = client.info()
    if not info.loaded:
        sys.exit("The model service has no model loaded.")
    args.out.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.model == "specialist" else "_" + args.model.replace("-", "")
    cache_file = args.out / f"pred_cache_project{args.project}{suffix}.json"

    with SessionLocal() as db:
        labels = [
            c.name
            for c in db.scalars(
                select(LabelClass)
                .where(LabelClass.project_id == args.project)
                .order_by(LabelClass.position, LabelClass.id)
            )
        ]
        try:
            choice = choose(info, args.model, labels)
        except ModelChoiceError as exc:
            sys.exit(str(exc))
        if choice.labels:
            print(f"Zero-shot prompts: {', '.join(choice.labels)}")
        calib_rows = _load_split(db, args.project, args.calib_split)
        test_rows = _load_split(db, args.project, args.test_split)
    if not calib_rows or not test_rows:
        sys.exit(f"No images in split '{args.calib_split}' or '{args.test_split}' of this project.")
    print(f"{len(calib_rows)} calibration and {len(test_rows)} test images.")
    calib, model = _predict_all(
        calib_rows, client, storage, cache_file, args.threshold, "calib", choice
    )
    test, model = _predict_all(
        test_rows, client, storage, cache_file, args.threshold, "test", choice
    )

    meta = {
        "model": model,
        "threshold": args.threshold,
        "n_calib_images": len(calib),
        "n_test_images": len(test),
        "resplits": args.resplits,
        "recall_ceiling_test": recall_ceiling(test),
        "recall_ceiling_calib": recall_ceiling(calib),
    }
    fixed = fixed_split_report(calib, test)
    resplit = resplit_report(calib + test, len(calib), args.resplits, args.seed)
    detection = detection_report(test)
    md = to_markdown(meta, fixed, resplit, detection)
    (args.out / f"conformal_project{args.project}{suffix}.md").write_text(md)
    (args.out / f"conformal_project{args.project}{suffix}.json").write_text(
        json.dumps(
            {"meta": meta, "fixed_split": fixed, "resplits": resplit, "detection": detection},
            indent=2,
        )
    )
    print()
    print(md)
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()

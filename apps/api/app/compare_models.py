"""Compare two detectors on the same test images, with confidence intervals.

Reads the prediction caches written by `python -m app.evaluate` (one per model) and the
reference boxes of the project, then reports for each model the mAP@[.5:.95] with a 95%
interval (resampling whole images) and the paired difference. If the interval of the
difference contains 0, the models are not significantly different on this test set.

    python -m app.compare_models --project 2 \
        --a /reports/pred_cache_project2.json --b /reports/pred_cache_project2_openvocab.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.conformal import Item
from app.detection_metrics import bootstrap_map, coco_map, paired_bootstrap_map


def to_images(rows, cache: dict) -> list[tuple[list[Item], list[Item]]]:
    """(predictions, reference boxes) per image, in the order of `rows`."""
    entries = cache["images"]
    out = []
    for image, gts in rows:
        preds = [Item(c, x, y, w, h, s) for c, s, x, y, w, h in entries[image.sha256]]
        out.append((preds, gts))
    return out


def compare(a: list, b: list, n_boot: int = 200, seed: int = 0) -> dict:
    return {
        "a": {**coco_map(a), "ci95": bootstrap_map(a, n_boot, seed)},
        "b": {**coco_map(b), "ci95": bootstrap_map(b, n_boot, seed)},
        "paired": paired_bootstrap_map(a, b, n_boot, seed),
    }


def to_markdown(res: dict, name_a: str, name_b: str, split: str) -> str:
    def row(name: str, r: dict) -> str:
        ci = r["ci95"]
        return (
            f"| {name} | {r['map']:.3f} ({ci['lo']:.3f} to {ci['hi']:.3f}) | "
            f"{r['ap50']:.3f} | {r['ap75']:.3f} |"
        )

    p = res["paired"]
    verdict = "significant" if p["significant"] else "not significant"
    lines = [
        f"# Model comparison on the '{split}' split ({res['a']['n_objects']} objects)",
        "",
        "| Model | mAP@[.5:.95] (95% interval) | AP50 | AP75 |",
        "|---|---|---|---|",
        row(name_a, res["a"]),
        row(name_b, res["b"]),
        "",
        f"Paired difference {name_a} minus {name_b}: {p['diff']:+.3f} "
        f"(95% interval {p['lo']:+.3f} to {p['hi']:+.3f}), {verdict}. "
        f"Intervals come from {p['n_boot']} resamples of whole images.",
        "",
        "| Class | AP " + name_a + " | AP " + name_b + " |",
        "|---|---|---|",
    ]
    for c in sorted(set(res["a"]["per_class_map"]) | set(res["b"]["per_class_map"])):
        lines.append(
            f"| {c} | {res['a']['per_class_map'].get(c, 0):.3f} | "
            f"{res['b']['per_class_map'].get(c, 0):.3f} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--project", type=int, required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--a", type=Path, required=True, help="prediction cache of model A")
    ap.add_argument("--b", type=Path, required=True, help="prediction cache of model B")
    ap.add_argument("--name-a", default="specialist")
    ap.add_argument("--name-b", default="open-vocabulary")
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--out", type=Path, default=Path("/reports"))
    args = ap.parse_args(argv)

    from app.db import SessionLocal
    from app.evaluate import _load_split

    with SessionLocal() as db:
        rows = _load_split(db, args.project, args.split)
    if not rows:
        sys.exit(f"No images in split '{args.split}' of project {args.project}.")
    caches = [json.loads(p.read_text()) for p in (args.a, args.b)]
    for p, c in zip((args.a, args.b), caches, strict=True):
        missing = [i.sha256 for i, _ in rows if i.sha256 not in c["images"]]
        if missing:
            sys.exit(f"{p} has no predictions for {len(missing)} images; run app.evaluate first.")
    res = compare(*(to_images(rows, c) for c in caches), n_boot=args.n_boot)
    md = to_markdown(res, args.name_a, args.name_b, args.split)
    args.out.mkdir(parents=True, exist_ok=True)
    stem = f"compare_project{args.project}_{args.name_a}_vs_{args.name_b}"
    (args.out / f"{stem}.md").write_text(md)
    (args.out / f"{stem}.json").write_text(json.dumps(res, indent=2))
    print(md)
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()

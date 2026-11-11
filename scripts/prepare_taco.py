#!/usr/bin/env python3
"""Download and prepare the TACO litter dataset for AnnoPilot.

Steps: fetch official annotations, download images (resumable), merge the 60
TACO classes into 9 groups, validate polygons, make a seeded image-level
split (train/val/calib/test), and write a COCO file plus a dataset report.

Standard library only. Usage (from the repo root):
    python scripts/prepare_taco.py            # full run (~2.4 GB)
    python scripts/prepare_taco.py --limit 40 # quick test
Re-running resumes: images already on disk are skipped.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ANN_URL = "https://raw.githubusercontent.com/pedropro/TACO/master/data/annotations.json"
UA = {"User-Agent": "annopilot-dataset-prep/0.1 (student project)"}

# TACO category id -> group. Ids and names verified against the official file.
GROUPS: dict[str, list[int]] = {
    "bottle": [4, 5, 6],
    "cap_lid": [7, 8, 27, 28],
    "can_metal": [0, 10, 11, 12, 50, 52],
    "cup_container": [20, 21, 23, 24, 43, 44, 45, 47, 26],
    "carton_paper": [13, 14, 15, 16, 17, 18, 19, 30, 31, 32, 33, 34, 35],
    "bag_wrapper": [36, 37, 38, 39, 40, 41, 42],
    "cigarette": [59],
    "plastic_misc": [22, 46, 29, 48, 49, 54, 55, 56, 57],
    "other": [1, 2, 3, 9, 25, 51, 53, 58],
}
SPLITS = {"train": 0.55, "val": 0.10, "calib": 0.15, "test": 0.20}


def fetch(url: str, dest: Path, retries: int = 3) -> bool:
    """Download url to dest atomically. Returns True on success."""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) < 1000:
                raise ValueError("response too small")
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return True
        except Exception:  # noqa: BLE001 - network errors vary; retry then report
            time.sleep(1.5 * (attempt + 1))
    return False


def is_jpeg(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            return f.read(2) == b"\xff\xd8"
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/taco", type=Path)
    ap.add_argument("--annotations", type=Path, help="use a local annotations.json")
    ap.add_argument("--limit", type=int, default=0, help="only first N images")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--skip-images", action="store_true", help="annotations only")
    args = ap.parse_args()

    out: Path = args.out
    img_dir = out / "images"
    out.mkdir(parents=True, exist_ok=True)

    raw_path = args.annotations or out / "annotations_raw.json"
    if not raw_path.exists():
        print("Downloading official annotations ...")
        if not fetch(ANN_URL, raw_path):
            print("ERROR: could not download annotations.json", file=sys.stderr)
            return 1
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    cats = {c["id"]: c for c in raw["categories"]}
    assert len(cats) == 60, "unexpected TACO version"

    id_to_group = {cid: g for g, ids in GROUPS.items() for cid in ids}
    missing = set(cats) - set(id_to_group)
    assert not missing, f"unmapped categories: {missing}"

    images = sorted(raw["images"], key=lambda i: i["file_name"])
    if args.limit:
        images = images[: args.limit]

    # ---- download images ----
    ok_ids: set[int] = set()
    failed: list[str] = []
    if args.skip_images:
        ok_ids = {i["id"] for i in images}
    else:
        todo = []
        for im in images:
            dest = img_dir / im["file_name"]
            if dest.exists() and is_jpeg(dest):
                ok_ids.add(im["id"])
            else:
                todo.append((im, dest))
        print(f"{len(ok_ids)} images already present, {len(todo)} to download")
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(fetch, im["flickr_url"], d): im for im, d in todo}
            for n, fut in enumerate(as_completed(futs), 1):
                im = futs[fut]
                if fut.result() and is_jpeg(img_dir / im["file_name"]):
                    ok_ids.add(im["id"])
                else:
                    failed.append(im["file_name"])
                if n % 50 == 0 or n == len(todo):
                    print(f"  {n}/{len(todo)} done, {len(failed)} failed")

    # ---- validate annotations, merge classes ----
    anns, dropped = [], Counter()
    for a in raw["annotations"]:
        if a["image_id"] not in ok_ids:
            continue
        polys = [p for p in a.get("segmentation") or [] if len(p) >= 6]
        _x, _y, w, h = a["bbox"]
        if not polys:
            dropped["no_valid_polygon"] += 1
            continue
        if w < 2 or h < 2:
            dropped["tiny_box"] += 1
            continue
        anns.append({**a, "segmentation": polys, "orig_category_id": a["category_id"]})

    group_names = list(GROUPS)
    group_id = {g: i + 1 for i, g in enumerate(group_names)}
    for new_id, a in enumerate(anns, 1):
        a["id"] = new_id
        a["category_id"] = group_id[id_to_group[a["orig_category_id"]]]
        a["iscrowd"] = 0

    # ---- seeded image-level split ----
    keep = [i for i in images if i["id"] in ok_ids]
    rng = random.Random(args.seed)
    order = [i["id"] for i in keep]
    rng.shuffle(order)
    split_of: dict[int, str] = {}
    start = 0
    names = list(SPLITS)
    for k, name in enumerate(names):
        end = (
            len(order)
            if k == len(names) - 1
            else start + round(len(order) * SPLITS[name])
        )
        for iid in order[start:end]:
            split_of[iid] = name
        start = end

    coco = {
        "info": {
            "description": "TACO merged into 9 groups for AnnoPilot",
            "source": "http://tacodataset.org (CC BY 4.0 per dataset mirrors; verify before redistribution)",
            "seed": args.seed,
        },
        "licenses": [],
        "categories": [{"id": group_id[g], "name": g} for g in group_names],
        "images": [{**i, "split": split_of[i["id"]]} for i in keep],
        "annotations": anns,
    }
    (out / "taco_groups.json").write_text(json.dumps(coco), encoding="utf-8")
    (out / "splits.json").write_text(
        json.dumps(
            {s: sorted(i for i, v in split_of.items() if v == s) for s in SPLITS}
        ),
        encoding="utf-8",
    )
    with (out / "attribution.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["file_name", "source_url", "split"])
        for im in keep:
            wr.writerow([im["file_name"], im["flickr_url"], split_of[im["id"]]])

    # ---- report ----
    per_split_ann = Counter()
    per_group = Counter()
    ann_split = {i["id"]: split_of[i["id"]] for i in keep}
    for a in anns:
        per_split_ann[ann_split[a["image_id"]]] += 1
        per_group[group_names[a["category_id"] - 1]] += 1
    lines = [
        "# TACO preparation report",
        f"- images used: {len(keep)} of {len(images)} (failed downloads: {len(failed)})",
        f"- annotations kept: {len(anns)} (dropped: {dict(dropped)})",
        "",
        "| split | images | annotations |",
        "|---|---|---|",
    ]
    for s in SPLITS:
        n_img = sum(1 for v in split_of.values() if v == s)
        lines.append(f"| {s} | {n_img} | {per_split_ann[s]} |")
    lines += ["", "| group | annotations |", "|---|---|"]
    lines += [f"| {g} | {per_group[g]} |" for g in group_names]
    if failed:
        lines += [
            "",
            "Failed (re-run the script to retry):",
            *[f"- {f}" for f in failed[:50]],
        ]
    (out / "DATASET_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {out / 'taco_groups.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

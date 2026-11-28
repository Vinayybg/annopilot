"""Build a small second-domain test set from Open Images V7 (validation split).

Why: the TACO litter data is the domain the specialist detector was trained on. To show that
the annotation tool works for other image types and other, user-defined labels, this script
builds a small dataset of six classes the litter model has never seen. Ground truth are the
boxes of the manually drawn Open Images instance masks.

    python scripts/prepare_oi.py                       # six default classes, 20 images each
    python scripts/prepare_oi.py --per-class 30 --seed 1

Needs only the Python standard library and a network connection. The class list and the mask
boxes are read from data/oi_meta (see scripts/select_oi_classes.py, which downloads them); the
image list with licenses is downloaded once. Output (data/oi): images/, oi_subset.json (COCO,
every image has a 'split' of calib or test), attribution.csv (author and license per image).
Open Images annotations are CC BY 4.0; the images are CC BY 2.0 and need attribution.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import struct
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

IMAGES_URL = (
    "https://storage.googleapis.com/openimages/2018_04/validation/"
    "validation-images-with-rotation.csv"
)
MIRROR = "https://open-images-dataset.s3.amazonaws.com/validation/{image_id}.jpg"

DEFAULT_CLASSES = [
    "Vehicle registration plate",
    "Guitar",
    "Camera",
    "Hamburger",
    "Parrot",
    "Boot",
]


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a JPEG header, or None if the bytes are not a JPEG."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        (length,) = struct.unpack(">H", data[i + 2 : i + 4])
        if marker in range(0xC0, 0xD0) and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return w, h
        i += 2 + length
    return None


def load_label_ids(meta: Path, names: list[str]) -> dict[str, str]:
    """Display name -> Open Images label id."""
    wanted = {n.lower(): n for n in names}
    out: dict[str, str] = {}
    with (meta / "class-descriptions.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[1].lower() in wanted:
                out[wanted[row[1].lower()]] = row[0]
    missing = [n for n in names if n not in out]
    if missing:
        sys.exit(f"Classes not found in class-descriptions.csv: {missing}")
    return out


def load_boxes(
    meta: Path, label_ids: set[str]
) -> dict[str, list[tuple[str, float, float, float, float]]]:
    """image id -> [(label id, xmin, xmax, ymin, ymax)] (normalised) from the mask boxes."""
    boxes: dict[str, list] = defaultdict(list)
    with (meta / "validation-segmentation.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["LabelName"] in label_ids:
                boxes[r["ImageID"]].append(
                    (
                        r["LabelName"],
                        float(r["BoxXMin"]),
                        float(r["BoxXMax"]),
                        float(r["BoxYMin"]),
                        float(r["BoxYMax"]),
                    )
                )
    return boxes


def load_image_info(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return {r["ImageID"]: r for r in csv.DictReader(f)}


def select_images(
    boxes: dict[str, list],
    info: dict[str, dict],
    label_of: dict[str, str],
    per_class: int,
    seed: int,
) -> list[str]:
    """Up to per_class usable images per class, reproducible for a seed."""
    rng = random.Random(seed)
    chosen: list[str] = []
    for label in sorted(label_of):
        candidates = sorted(
            i
            for i, bs in boxes.items()
            if i in info
            and i not in chosen
            and info[i].get("Rotation", "") in ("", "0", "0.0")
            and any(b[0] == label for b in bs)
        )
        rng.shuffle(candidates)
        chosen += candidates[:per_class]
    return chosen


def split_images(ids: list[str], seed: int, calib_share: float = 1 / 3) -> dict[str, str]:
    rng = random.Random(seed + 1)
    order = sorted(ids)
    rng.shuffle(order)
    n_calib = round(len(order) * calib_share)
    return {i: ("calib" if k < n_calib else "test") for k, i in enumerate(order)}


def fetch(url: str, retries: int = 2) -> bytes | None:
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except Exception:  # noqa: BLE001 - any network problem means: try the next source
            time.sleep(1 + attempt)
    return None


def build_coco(
    ids: list[str],
    sizes: dict[str, tuple[int, int]],
    boxes: dict[str, list],
    names: dict[str, str],
    split: dict[str, str],
) -> dict:
    """COCO dict; category id i+1 follows the order of `names` (label id -> display name)."""
    cat_id = {lab: k + 1 for k, lab in enumerate(names)}
    images, anns = [], []
    for n, iid in enumerate(sorted(ids), 1):
        w, h = sizes[iid]
        images.append(
            {"id": n, "file_name": f"{iid}.jpg", "width": w, "height": h, "split": split[iid]}
        )
        for lab, x0, x1, y0, y1 in boxes[iid]:
            bw, bh = (x1 - x0) * w, (y1 - y0) * h
            if bw < 2 or bh < 2:
                continue
            anns.append(
                {
                    "id": len(anns) + 1,
                    "image_id": n,
                    "category_id": cat_id[lab],
                    "bbox": [round(x0 * w, 2), round(y0 * h, 2), round(bw, 2), round(bh, 2)],
                    "area": round(bw * bh, 2),
                    "iscrowd": 0,
                }
            )
    cats = [{"id": cat_id[lab], "name": nm.lower()} for lab, nm in names.items()]
    return {"images": images, "annotations": anns, "categories": cats}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--meta-dir", type=Path, default=Path("data/oi_meta"))
    ap.add_argument("--out", type=Path, default=Path("data/oi"))
    ap.add_argument("--classes", nargs="+", default=DEFAULT_CLASSES)
    ap.add_argument("--per-class", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--images-url", default=IMAGES_URL)
    args = ap.parse_args(argv)

    label_ids = load_label_ids(args.meta_dir, args.classes)
    label_of = {lab: nm for nm, lab in label_ids.items()}  # label id -> display name
    boxes = load_boxes(args.meta_dir, set(label_of))
    info_file = args.meta_dir / "validation-images-with-rotation.csv"
    if not info_file.exists():
        print("Downloading the image list (once) ...")
        data = fetch(args.images_url)
        if data is None:
            sys.exit(
                f"Could not download {args.images_url}; pass --images-url with a working link."
            )
        info_file.write_bytes(data)
    info = load_image_info(info_file)

    ids = select_images(boxes, info, label_of, args.per_class, args.seed)
    print(f"{len(ids)} images selected for {len(label_of)} classes; downloading ...")
    img_dir = args.out / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    sizes: dict[str, tuple[int, int]] = {}
    for k, iid in enumerate(ids, 1):
        path = img_dir / f"{iid}.jpg"
        data = path.read_bytes() if path.exists() else None
        if data is None:
            data = fetch(info[iid]["OriginalURL"]) or fetch(MIRROR.format(image_id=iid))
        size = jpeg_size(data) if data else None
        if size is None:
            print(f"  skipped {iid}: download failed or not a JPEG", file=sys.stderr)
            continue
        path.write_bytes(data)
        sizes[iid] = size
        if k % 20 == 0:
            print(f"  {k}/{len(ids)}")
    ids = [i for i in ids if i in sizes]
    split = split_images(ids, args.seed)
    names = {lab: label_of[lab] for lab in label_of}
    coco = build_coco(ids, sizes, boxes, names, split)
    (args.out / "oi_subset.json").write_text(json.dumps(coco), encoding="utf-8")
    with (args.out / "attribution.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["file_name", "author", "license", "landing_page", "title", "split"])
        for iid in sorted(ids):
            r = info[iid]
            wr.writerow(
                [
                    f"{iid}.jpg",
                    r["Author"],
                    r["License"],
                    r["OriginalLandingURL"],
                    r["Title"],
                    split[iid],
                ]
            )
    per_split = defaultdict(int)
    for s in split.values():
        per_split[s] += 1
    print(
        f"Wrote {args.out}/oi_subset.json: {len(coco['images'])} images, "
        f"{len(coco['annotations'])} boxes, splits {dict(per_split)}"
    )
    per_class = defaultdict(int)
    for a in coco["annotations"]:
        per_class[a["category_id"]] += 1
    for c in coco["categories"]:
        print(f"  {c['name']}: {per_class[c['id']]} boxes")


if __name__ == "__main__":
    main()

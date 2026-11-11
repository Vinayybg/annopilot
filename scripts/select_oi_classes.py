#!/usr/bin/env python3
"""List Open Images V7 classes that have instance masks in validation/test and are NOT in COCO.

Why: the evaluation needs ground-truth masks and boxes (Open Images validation/test masks were
drawn manually) and a domain gap versus COCO, so a COCO-pretrained detector is weak zero-shot and
fine-tuning shows a measurable gain.

Usage:
    python scripts/select_oi_classes.py --out oi_class_candidates.csv
    python scripts/select_oi_classes.py --meta-dir data/oi_meta   # reuse downloaded files

Only the Python standard library is needed. Files are cached in --meta-dir.
The default URLs are the official Open Images download locations; if one of them has moved, pass
the right URL with the matching --*-url option (see https://storage.googleapis.com/openimages/web/download_v7.html).
"""

from __future__ import annotations

import argparse
import csv
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

CLASS_URL = "https://storage.googleapis.com/openimages/v7/oidv7-class-descriptions.csv"
VAL_SEG_URL = "https://storage.googleapis.com/openimages/v5/validation-annotations-object-segmentation.csv"
TEST_SEG_URL = "https://storage.googleapis.com/openimages/v5/test-annotations-object-segmentation.csv"

# COCO's 80 class names plus common Open Images spellings of the same concepts.
COCO_NAMES = {
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "airplane",
    "bus",
    "train",
    "truck",
    "boat",
    "traffic light",
    "fire hydrant",
    "stop sign",
    "parking meter",
    "bench",
    "bird",
    "cat",
    "dog",
    "horse",
    "sheep",
    "cow",
    "elephant",
    "bear",
    "zebra",
    "giraffe",
    "backpack",
    "umbrella",
    "handbag",
    "tie",
    "suitcase",
    "frisbee",
    "skis",
    "snowboard",
    "sports ball",
    "kite",
    "baseball bat",
    "baseball glove",
    "skateboard",
    "surfboard",
    "tennis racket",
    "bottle",
    "wine glass",
    "cup",
    "fork",
    "knife",
    "spoon",
    "bowl",
    "banana",
    "apple",
    "sandwich",
    "orange",
    "broccoli",
    "carrot",
    "hot dog",
    "pizza",
    "donut",
    "cake",
    "chair",
    "couch",
    "potted plant",
    "bed",
    "dining table",
    "toilet",
    "tv",
    "laptop",
    "mouse",
    "remote",
    "keyboard",
    "cell phone",
    "microwave",
    "oven",
    "toaster",
    "sink",
    "refrigerator",
    "book",
    "clock",
    "vase",
    "scissors",
    "teddy bear",
    "hair drier",
    "toothbrush",
    # Open Images spellings / near-synonyms
    "man",
    "woman",
    "boy",
    "girl",
    "human face",
    "human body",
    "aircraft",
    "tire",
    "wheel",
    "television",
    "sofa",
    "table",
    "coffee table",
    "kitchen table",
    "mobile phone",
    "computer keyboard",
    "computer mouse",
    "ball",
    "football",
    "tennis ball",
    "wine",
    "drinking glass",
    "mug",
    "coffee cup",
    "houseplant",
    "flowerpot",
    "toy",
    "bag",
    "luggage and bags",
    "street light",
    "traffic sign",
    "brown bear",
    "polar bear",
}


def download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url}", file=sys.stderr)
    try:
        urllib.request.urlretrieve(url, dest)
    except Exception as exc:  # noqa: BLE001
        sys.exit(
            f"Could not download {url}: {exc}\n"
            "Download the file manually from the Open Images download page and put it in "
            f"{dest.parent} as {dest.name}."
        )
    return dest


def load_class_names(path: Path) -> dict[str, str]:
    names: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.reader(fh):
            if len(row) >= 2 and row[0] != "LabelName":
                names[row[0]] = row[1]
    return names


def count_images_per_class(path: Path) -> dict[str, set[str]]:
    images: dict[str, set[str]] = defaultdict(set)
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            images[row["LabelName"]].add(row["ImageID"])
    return images


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--meta-dir", type=Path, default=Path("data/oi_meta"))
    parser.add_argument("--out", type=Path, default=Path("oi_class_candidates.csv"))
    parser.add_argument(
        "--min-images", type=int, default=150, help="min val+test images per class"
    )
    parser.add_argument("--class-url", default=CLASS_URL)
    parser.add_argument("--val-seg-url", default=VAL_SEG_URL)
    parser.add_argument("--test-seg-url", default=TEST_SEG_URL)
    parser.add_argument("--top", type=int, default=40, help="rows to print")
    args = parser.parse_args()

    classes = load_class_names(
        download(args.class_url, args.meta_dir / "class-descriptions.csv")
    )
    val = count_images_per_class(
        download(args.val_seg_url, args.meta_dir / "validation-segmentation.csv")
    )
    test = count_images_per_class(
        download(args.test_seg_url, args.meta_dir / "test-segmentation.csv")
    )

    rows = []
    for label in sorted(set(val) | set(test)):
        name = classes.get(label, label)
        n_val, n_test = len(val.get(label, ())), len(test.get(label, ()))
        total = len(val.get(label, set()) | test.get(label, set()))
        in_coco = name.lower() in COCO_NAMES
        rows.append((name, label, n_val, n_test, total, in_coco))

    keep = [r for r in rows if r[4] >= args.min_images and not r[5]]
    keep.sort(key=lambda r: r[4], reverse=True)

    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["class_name", "label_id", "val_images", "test_images", "total_images"]
        )
        for name, label, n_val, n_test, total, _ in keep:
            writer.writerow([name, label, n_val, n_test, total])

    print(f"\nClasses with masks in val/test: {len(rows)}")
    print(
        f"Not in COCO and >= {args.min_images} images: {len(keep)}  (written to {args.out})\n"
    )
    print(f"{'class':32} {'val':>6} {'test':>6} {'total':>6}")
    for name, _label, n_val, n_test, total, _ in keep[: args.top]:
        print(f"{name:32} {n_val:>6} {n_test:>6} {total:>6}")


if __name__ == "__main__":
    main()

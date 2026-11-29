"""Turn an unzipped AnnoPilot COCO export into the folder layout RF-DETR trains on.

AnnoPilot writes one annotations.json plus an images/ folder. RF-DETR wants
<dataset>/train, <dataset>/valid and <dataset>/test, each with its images and a
_annotations.coco.json. This script makes that layout with a seeded split by image, so the same
image never lands in two splits. Images are copied (symlinks are unreliable on Windows).

    python scripts/export_to_rfdetr.py my_export/ rfdetr_dataset/ --seed 0
"""

import argparse
import json
import random
import shutil
from pathlib import Path


def split_images(
    images: list[dict], valid: float, test: float, seed: int
) -> dict[str, list[dict]]:
    ordered = sorted(images, key=lambda i: i["id"])
    random.Random(seed).shuffle(ordered)
    n_valid = max(1, round(len(ordered) * valid)) if len(ordered) >= 3 else 0
    n_test = max(1, round(len(ordered) * test)) if len(ordered) >= 3 else 0
    return {
        "valid": ordered[:n_valid],
        "test": ordered[n_valid : n_valid + n_test],
        "train": ordered[n_valid + n_test :],
    }


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument("export_dir", type=Path, help="the unzipped AnnoPilot COCO export")
    p.add_argument(
        "out_dir", type=Path, help="where to write the train/valid/test folders"
    )
    p.add_argument(
        "--valid", type=float, default=0.1, help="share of images for validation"
    )
    p.add_argument(
        "--test", type=float, default=0.1, help="share of images for the test split"
    )
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    coco = json.loads(
        (args.export_dir / "annotations.json").read_text(encoding="utf-8")
    )
    splits = split_images(coco["images"], args.valid, args.test, args.seed)
    for name, images in splits.items():
        ids = {i["id"] for i in images}
        folder = args.out_dir / name
        folder.mkdir(parents=True, exist_ok=True)
        for image in images:
            src = args.export_dir / image["file_name"]
            shutil.copyfile(src, folder / Path(image["file_name"]).name)
        out = {
            "info": coco.get("info", {}),
            "licenses": [],
            "categories": coco["categories"],
            "images": [{**i, "file_name": Path(i["file_name"]).name} for i in images],
            "annotations": [a for a in coco["annotations"] if a["image_id"] in ids],
        }
        (folder / "_annotations.coco.json").write_text(
            json.dumps(out), encoding="utf-8"
        )
        print(f"{name}: {len(images)} images, {len(out['annotations'])} boxes")


if __name__ == "__main__":
    main()

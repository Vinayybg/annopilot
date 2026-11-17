"""Import a COCO dataset into a running AnnoPilot project through its HTTP API.

Stdlib only. Safe to re-run: images are matched by sha256 and annotations are only added to
images that have none yet.

    python scripts/import_coco.py --project 1 --coco data/taco/taco_groups.json \
        --images data/taco/images --split calib

COCO polygons become polygon annotations (the box is derived from them); annotations without a
polygon become boxes. Imported annotations are ground truth: source=manual, status=accepted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path
from urllib import error, request


def call(method: str, url: str, body: dict | None = None) -> object:
    data = json.dumps(body).encode() if body is not None else None
    req = request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("content-type", "application/json")
    try:
        with request.urlopen(req, timeout=300) as r:
            raw = r.read()
    except error.HTTPError as exc:
        raise SystemExit(
            f"{method} {url} -> {exc.code}: {exc.read().decode()[:300]}"
        ) from None
    return json.loads(raw) if raw else None


def try_post(url: str, body: dict) -> bool:
    """POST JSON; False when the API rejects it (HTTP 4xx) instead of aborting the import."""
    req = request.Request(url, data=json.dumps(body).encode(), method="POST")
    req.add_header("content-type", "application/json")
    try:
        with request.urlopen(req, timeout=300):
            return True
    except error.HTTPError as exc:
        if 400 <= exc.code < 500:
            return False
        raise SystemExit(
            f"POST {url} -> {exc.code}: {exc.read().decode()[:300]}"
        ) from None


def upload(url: str, path: Path, split: str | None) -> dict:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    if split:
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="split"\r\n\r\n{split}\r\n'.encode()
        )
    parts.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="files"; '
            f'filename="{path.name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        ).encode()
        + path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    req = request.Request(url, data=b"".join(parts), method="POST")
    req.add_header("content-type", f"multipart/form-data; boundary={boundary}")
    try:
        with request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())
    except error.HTTPError as exc:
        raise SystemExit(
            f"upload {path.name} -> {exc.code}: {exc.read().decode()[:300]}"
        ) from None


def rings_from_coco(segmentation: object) -> list[list[list[float]]] | None:
    """COCO polygon [[x1,y1,x2,y2,...], ...] -> rings of [x, y]; None for RLE or empty."""
    if not isinstance(segmentation, list):
        return None
    rings = []
    for flat in segmentation:
        if isinstance(flat, list) and len(flat) >= 6 and len(flat) % 2 == 0:
            rings.append([[flat[i], flat[i + 1]] for i in range(0, len(flat), 2)])
    return rings or None


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--api", default="http://localhost:8080/api")
    ap.add_argument("--project", type=int, required=True)
    ap.add_argument("--coco", type=Path, required=True)
    ap.add_argument(
        "--images",
        type=Path,
        required=True,
        help="folder the file_name paths are relative to",
    )
    ap.add_argument(
        "--split",
        action="append",
        help="only import this split (repeatable; uses the 'split' field of each image)",
    )
    ap.add_argument("--limit", type=int, help="import at most this many images")
    ap.add_argument(
        "--unlabeled-split",
        action="append",
        default=[],
        help="import this split WITHOUT its annotations (repeatable); it becomes the "
        "unlabeled pool for auto-labeling",
    )
    ap.add_argument(
        "--unlabeled-limit",
        type=int,
        help="import at most this many images from the unlabeled splits",
    )
    args = ap.parse_args()

    coco = json.loads(args.coco.read_text(encoding="utf-8"))
    base = f"{args.api}/projects/{args.project}"

    # Classes: match by name, create what is missing.
    classes = {c["name"].lower(): c["id"] for c in call("GET", f"{base}/classes")}  # type: ignore[union-attr]
    cat_to_class: dict[int, int] = {}
    for cat in coco["categories"]:
        key = cat["name"].lower()
        if key not in classes:
            created = call("POST", f"{base}/classes", {"name": cat["name"]})
            classes[key] = created["id"]  # type: ignore[index]
        cat_to_class[cat["id"]] = classes[key]

    existing = {
        i["sha256"]: i
        for i in call("GET", f"{base}/images?limit=500")["items"]  # type: ignore[index]
    }
    # More than 500 images: page through the rest.
    total = call("GET", f"{base}/images?limit=1")["total"]  # type: ignore[index]
    offset = 500
    while offset < total:
        for i in call("GET", f"{base}/images?limit=500&offset={offset}")["items"]:  # type: ignore[index]
            existing[i["sha256"]] = i
        offset += 500

    anns_by_image: dict[int, list[dict]] = {}
    for a in coco["annotations"]:
        anns_by_image.setdefault(a["image_id"], []).append(a)

    images = [
        i for i in coco["images"] if not args.split or i.get("split") in args.split
    ]
    if args.limit:
        images = images[: args.limit]
    unlabeled = {i["id"] for i in images if i.get("split") in args.unlabeled_split}
    if args.unlabeled_limit is not None:
        keep = set(sorted(unlabeled)[: args.unlabeled_limit])
        images = [i for i in images if i["id"] not in unlabeled or i["id"] in keep]
        unlabeled = keep

    n_up = n_ann = n_skip = n_dim = n_bad = 0
    for k, im in enumerate(images, 1):
        path = args.images / im["file_name"]
        if not path.exists():
            print(f"missing file, skipped: {path}", file=sys.stderr)
            n_skip += 1
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        row = existing.get(digest)
        if row is None:
            res = upload(f"{base}/images", path, im.get("split"))
            if not res["uploaded"]:
                print(f"not stored: {path.name}: {res['skipped']}", file=sys.stderr)
                n_skip += 1
                continue
            row = res["uploaded"][0]
            existing[digest] = row
            n_up += 1
        if (row["width"], row["height"]) != (im["width"], im["height"]):
            n_dim += 1
        anns = [] if im["id"] in unlabeled else anns_by_image.get(im["id"], [])
        have = call("GET", f"{args.api}/images/{row['id']}/annotations")
        if anns and not have:
            payload = []
            boxes = []
            for a in anns:
                item: dict = {"class_id": cat_to_class[a["category_id"]]}
                x, y, w, h = a["bbox"]
                box = {"x": x, "y": y, "w": w, "h": h}
                rings = rings_from_coco(a.get("segmentation"))
                if rings:
                    item["polygon"] = rings
                else:
                    item["bbox"] = box
                payload.append(item)
                boxes.append({"class_id": item["class_id"], "bbox": box})
            ann_url = f"{args.api}/images/{row['id']}/annotations"
            if try_post(f"{ann_url}/bulk", {"annotations": payload}):
                n_ann += len(payload)
            else:
                # One shape was rejected (bulk is all-or-nothing): add them one by one,
                # falling back from polygon to box, and count what cannot be stored.
                for item, fallback in zip(payload, boxes, strict=True):
                    if try_post(ann_url, item) or try_post(ann_url, fallback):
                        n_ann += 1
                    else:
                        n_bad += 1
        if k % 25 == 0 or k == len(images):
            print(
                f"{k}/{len(images)} images, {n_up} uploaded, {n_ann} annotations",
                flush=True,
            )

    print(f"done: {n_up} uploaded, {n_ann} annotations added, {n_skip} skipped")
    if n_bad:
        print(
            f"note: {n_bad} annotation(s) were too small or invalid and were skipped."
        )
    if n_dim:
        print(
            f"warning: {n_dim} image(s) have a different size in the API than in the COCO file "
            "(EXIF rotation?). Check the boxes on those images.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()

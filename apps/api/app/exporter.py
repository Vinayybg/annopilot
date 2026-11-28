"""Build a COCO dataset and a quality certificate from a project's reviewed annotations."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, effort, geometry
from app.models import Annotation, Image, LabelClass, Project

EXPORT_STATUSES = ("accepted", "auto_accepted")


def export_name(image: Image, resized: bool = False) -> str:
    """Unique file name inside the zip (original names repeat across folders)."""
    name = image.filename
    if resized:
        name = name.rsplit(".", 1)[0] + ".jpg"
    return f"images/{image.id:06d}_{name}"


def scale_for(image: Image, max_side: int | None) -> float:
    if not max_side:
        return 1.0
    return min(1.0, max_side / max(image.width, image.height))


def build_coco(
    db: Session,
    project: Project,
    splits: list[str] | None = None,
    max_side: int | None = None,
) -> tuple[dict, dict, list[Image]]:
    """Return (coco dict, certificate dict, images to include)."""
    classes = list(db.scalars(select(LabelClass).where(LabelClass.project_id == project.id)))
    classes.sort(key=lambda c: (c.position, c.id))
    cat_id = {c.id: i + 1 for i, c in enumerate(classes)}
    names = {c.id: c.name for c in classes}

    query = select(Image).where(Image.project_id == project.id)
    if splits:
        query = query.where(Image.split.in_(splits))
    images = list(db.scalars(query.order_by(Image.id)))

    coco_images, coco_anns = [], []
    by_source = Counter()
    per_class = Counter()
    models: Counter = Counter()
    n_ann = 0
    for image in images:
        f = scale_for(image, max_side)
        coco_images.append(
            {
                "id": image.id,
                "file_name": export_name(image, resized=bool(max_side)),
                "original_filename": image.filename,
                "width": round(image.width * f),
                "height": round(image.height * f),
                "split": image.split,
                "sha256": image.sha256,
            }
        )
        rows = db.scalars(
            select(Annotation)
            .where(Annotation.image_id == image.id, Annotation.status.in_(EXPORT_STATUSES))
            .order_by(Annotation.id)
        )
        for a in rows:
            n_ann += 1
            item = {
                "id": a.id,
                "image_id": image.id,
                "category_id": cat_id[a.class_id],
                "bbox": [round(v * f, 2) for v in (a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h)],
                "area": round(
                    (geometry.polygon_area(a.polygon) if a.polygon else a.bbox_w * a.bbox_h)
                    * f
                    * f,
                    2,
                ),
                "iscrowd": 0,
                "segmentation": (
                    [[round(c * f, 2) for p in ring for c in p] for ring in a.polygon]
                    if a.polygon
                    else []
                ),
                "annopilot": {"source": a.source, "status": a.status, "score": a.score},
            }
            coco_anns.append(item)
            by_source[(a.source, a.status)] += 1
            per_class[names[a.class_id]] += 1
            if a.model_name:
                models[a.model_name] += 1

    created = datetime.now(UTC).replace(microsecond=0).isoformat()
    coco = {
        "info": {
            "description": f"{project.name} (exported from AnnoPilot)",
            "version": "1.0",
            "date_created": created,
            "contributor": "AnnoPilot",
        },
        "licenses": [],
        "categories": [{"id": cat_id[c.id], "name": c.name} for c in classes],
        "images": coco_images,
        "annotations": coco_anns,
    }
    human = by_source[("manual", "accepted")] + by_source[("model", "accepted")]
    auto = by_source[("model", "auto_accepted")]
    error_control = audit.summary(db, project.id) if auto else None
    certificate = {
        "project": project.name,
        "exported_at": created,
        "images": len(images),
        "annotations": n_ann,
        "provenance": {
            "drawn_by_human": by_source[("manual", "accepted")],
            "model_suggestion_reviewed_by_human": by_source[("model", "accepted")],
            "model_auto_accepted_without_review": auto,
        },
        "human_verified_share": (human / n_ann) if n_ann else None,
        "per_class": dict(sorted(per_class.items())),
        "models": dict(models),
        "error_control": error_control,
        "effort": effort.summary(db, project.id),
        "images_resized_to_max_side": max_side,
        "note": (
            "Only annotations with status accepted or auto_accepted are exported. "
            "Rejected and still-unreviewed model proposals are left out."
        ),
    }
    return coco, certificate, images


README = """AnnoPilot export
================

annotations.json   COCO detection format (boxes, plus polygons where available)
images/            the images, named <image id>_<original file name>
certificate.json   how the labels came about: human-drawn, human-reviewed model
                   suggestions, and model labels accepted without review

COCO file_name entries are relative to this folder. Polygons are in the displayed
(EXIF-rotated) pixel frame; the image files themselves are unmodified.
"""


def _stem(file_name: str) -> str:
    return PurePosixPath(file_name).stem


def yolo_files(coco: dict) -> dict[str, str]:
    """YOLO detection files from a COCO dict: one label file per image, plus data.yaml.

    Each line is `class_index cx cy w h`, all normalised to 0..1; class indices start at 0
    in the order of `categories`.
    """
    index = {c["id"]: i for i, c in enumerate(coco["categories"])}
    per_image: dict[int, list[str]] = {im["id"]: [] for im in coco["images"]}
    size = {im["id"]: (im["width"], im["height"]) for im in coco["images"]}
    for a in coco["annotations"]:
        w, h = size[a["image_id"]]
        x, y, bw, bh = a["bbox"]
        x0, y0 = max(0.0, x), max(0.0, y)
        x1, y1 = min(float(w), x + bw), min(float(h), y + bh)
        if x1 <= x0 or y1 <= y0:
            continue
        per_image[a["image_id"]].append(
            f"{index[a['category_id']]} {(x0 + x1) / 2 / w:.6f} {(y0 + y1) / 2 / h:.6f} "
            f"{(x1 - x0) / w:.6f} {(y1 - y0) / h:.6f}"
        )
    files = {}
    for im in coco["images"]:
        lines = per_image[im["id"]]
        files[f"labels/{_stem(im['file_name'])}.txt"] = "\n".join(lines) + ("\n" if lines else "")
    names = "\n".join(f"  {i}: {c['name']}" for i, c in enumerate(coco["categories"]))
    files["data.yaml"] = f"path: .\ntrain: images\nval: images\nnames:\n{names}\n"
    return files


def voc_files(coco: dict) -> dict[str, str]:
    """Pascal VOC annotation files (one XML per image), pixel coordinates, 1-based like VOC."""
    cat = {c["id"]: c["name"] for c in coco["categories"]}
    per_image: dict[int, list[dict]] = {im["id"]: [] for im in coco["images"]}
    for a in coco["annotations"]:
        per_image[a["image_id"]].append(a)
    files = {}
    for im in coco["images"]:
        w, h = im["width"], im["height"]
        root = ET.Element("annotation")
        ET.SubElement(root, "folder").text = "images"
        ET.SubElement(root, "filename").text = PurePosixPath(im["file_name"]).name
        size = ET.SubElement(root, "size")
        ET.SubElement(size, "width").text = str(w)
        ET.SubElement(size, "height").text = str(h)
        ET.SubElement(size, "depth").text = "3"
        ET.SubElement(root, "segmented").text = "0"
        for a in per_image[im["id"]]:
            x, y, bw, bh = a["bbox"]
            xmin = max(1, round(x) + 1)
            ymin = max(1, round(y) + 1)
            xmax = min(w, round(x + bw))
            ymax = min(h, round(y + bh))
            if xmax < xmin or ymax < ymin:
                continue
            obj = ET.SubElement(root, "object")
            ET.SubElement(obj, "name").text = cat[a["category_id"]]
            ET.SubElement(obj, "pose").text = "Unspecified"
            ET.SubElement(obj, "truncated").text = "0"
            ET.SubElement(obj, "difficult").text = "0"
            box = ET.SubElement(obj, "bndbox")
            for tag, val in (("xmin", xmin), ("ymin", ymin), ("xmax", xmax), ("ymax", ymax)):
                ET.SubElement(box, tag).text = str(val)
        ET.indent(root)
        xml = ET.tostring(root, encoding="unicode") + "\n"
        files[f"Annotations/{_stem(im['file_name'])}.xml"] = xml
    return files


README_YOLO = """AnnoPilot export (YOLO format)
==============================

images/            the images, named <image id>_<original file name>
labels/            one .txt per image: class_index center_x center_y width height (0..1)
data.yaml          class names in index order
certificate.json   how the labels came about (human-drawn, reviewed, auto-accepted)
"""

README_VOC = """AnnoPilot export (Pascal VOC format)
====================================

images/            the images, named <image id>_<original file name>
Annotations/       one .xml per image: object names and pixel boxes (1-based, like VOC)
certificate.json   how the labels came about (human-drawn, reviewed, auto-accepted)
"""

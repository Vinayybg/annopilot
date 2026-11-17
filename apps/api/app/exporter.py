"""Build a COCO dataset and a quality certificate from a project's reviewed annotations."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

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

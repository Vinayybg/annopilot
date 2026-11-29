"""Dataset check: problems worth fixing before the labels are used to train a model.

Only boxes that would be exported count (EXPORT_STATUSES). Everything here is plain geometry
and counting, so a finding can be explained in one sentence and verified by looking at the image.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exporter import EXPORT_STATUSES
from app.models import Annotation, Image, LabelClass

FEW_BOXES = 10  # a label with fewer boxes than this is flagged as thin
LOPSIDED = 10.0  # most common label has this many times more boxes than the rarest
TINY_SIDE_PX = 8  # a box with a side shorter than this is hard to see and to learn from
TINY_AREA_SHARE = 0.0005  # ...or smaller than this share of the image
DUPLICATE_IOU = 0.85  # two boxes of one label on one image overlapping at least this much
EXAMPLES = 20


def iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    iw = min(ax + aw, bx + bw) - max(ax, bx)
    ih = min(ay + ah, by + bh) - max(ay, by)
    if iw <= 0 or ih <= 0:
        return 0.0
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


def is_tiny(w: float, h: float, width: int, height: int) -> bool:
    return min(w, h) < TINY_SIDE_PX or (w * h) / (width * height) < TINY_AREA_SHARE


def check(db: Session, project_id: int) -> dict:
    classes = list(
        db.scalars(
            select(LabelClass)
            .where(LabelClass.project_id == project_id)
            .order_by(LabelClass.position)
        )
    )
    images = {i.id: i for i in db.scalars(select(Image).where(Image.project_id == project_id))}
    rows = list(
        db.scalars(
            select(Annotation)
            .join(Image, Image.id == Annotation.image_id)
            .where(Image.project_id == project_id, Annotation.status.in_(EXPORT_STATUSES))
            .order_by(Annotation.id)
        )
    )

    per_class = {c.id: 0 for c in classes}
    by_image: dict[int, list[Annotation]] = {}
    tiny: list[dict] = []
    tiny_total = 0
    for a in rows:
        per_class[a.class_id] = per_class.get(a.class_id, 0) + 1
        by_image.setdefault(a.image_id, []).append(a)
        im = images[a.image_id]
        if is_tiny(a.bbox_w, a.bbox_h, im.width, im.height):
            tiny_total += 1
            if len(tiny) < EXAMPLES:
                tiny.append(
                    {
                        "image_id": im.id,
                        "filename": im.filename,
                        "annotation_id": a.id,
                        "width": round(a.bbox_w, 1),
                        "height": round(a.bbox_h, 1),
                    }
                )

    duplicates: list[dict] = []
    duplicates_total = 0
    for image_id, boxes in by_image.items():
        for i, a in enumerate(boxes):
            for b in boxes[i + 1 :]:
                if a.class_id != b.class_id:
                    continue
                overlap = iou(
                    (a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h),
                    (b.bbox_x, b.bbox_y, b.bbox_w, b.bbox_h),
                )
                if overlap >= DUPLICATE_IOU:
                    duplicates_total += 1
                    if len(duplicates) < EXAMPLES:
                        duplicates.append(
                            {
                                "image_id": image_id,
                                "filename": images[image_id].filename,
                                "annotation_ids": [a.id, b.id],
                                "iou": round(overlap, 2),
                            }
                        )

    empty = [i for i in images.values() if i.id not in by_image]
    counts = [
        {"class_id": c.id, "name": c.name, "color": c.color, "boxes": per_class[c.id]}
        for c in classes
    ]
    used = [c["boxes"] for c in counts if c["boxes"] > 0]
    ratio = round(max(used) / min(used), 1) if len(used) > 1 else None

    findings = []
    for c in counts:
        if c["boxes"] == 0:
            findings.append(f"No boxes for “{c['name']}”.")
        elif c["boxes"] < FEW_BOXES:
            findings.append(
                f"Only {c['boxes']} boxes for “{c['name']}”; a model needs more examples."
            )
    if ratio is not None and ratio >= LOPSIDED:
        findings.append(f"The biggest label has {ratio:g} times more boxes than the smallest.")
    if tiny_total:
        findings.append(f"{tiny_total} box(es) are tiny (a side under {TINY_SIDE_PX} px).")
    if duplicates_total:
        findings.append(
            f"{duplicates_total} pair(s) of boxes of the same label overlap almost completely."
        )
    if empty:
        findings.append(f"{len(empty)} image(s) have no boxes.")

    return {
        "images": len(images),
        "boxes": len(rows),
        "per_class": counts,
        "imbalance_ratio": ratio,
        "tiny": {"total": tiny_total, "examples": tiny},
        "duplicates": {"total": duplicates_total, "examples": duplicates},
        "empty_images": {
            "total": len(empty),
            "examples": [{"image_id": i.id, "filename": i.filename} for i in empty[:EXAMPLES]],
        },
        "findings": findings,
    }

"""Effort-saved meter: what the labeled boxes cost compared with drawing every one by hand.

Each exported-quality box ends in one of four ways:
  drawn      a human drew it
  confirmed  a model suggestion that a human accepted unchanged
  corrected  a model suggestion that a human accepted after moving it or changing its class
  auto       accepted without review (error-controlled)
Only images that went through the assisted route (at least one model-made box) are counted, so
imported or hand-labeled reference images do not dilute the result.
Suggestions the reviewer rejected are not boxes, but they cost time, so they are counted as a
fifth action ("rejected") and included in the assisted time.
The time per action is the median time spent per box (the gaps before its own logged actions;
pauses over 20 s are ignored, so breaks, waiting and bulk imports do not count); with too few
samples an assumed default is used and flagged as such.
"""

from __future__ import annotations

from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Annotation, AnnotationEvent, Image

ASSUMED_SECONDS = {
    "drawn": 8.0,
    "confirmed": 1.5,
    "corrected": 5.0,
    "rejected": 1.0,
    "auto": 0.0,
}
MIN_SAMPLES = 10
GAP_MIN, GAP_MAX = 1.0, 20.0


def _changed(before: dict | None, after: dict | None) -> bool:
    if not before or not after:
        return False
    return before.get("bbox") != after.get("bbox") or before.get("class_id") != after.get(
        "class_id"
    )


def summary(db: Session, project_id: int) -> dict:
    assisted_images = select(Annotation.image_id).where(Annotation.source == "model")
    anns = list(
        db.scalars(
            select(Annotation)
            .join(Image, Image.id == Annotation.image_id)
            .where(
                Image.project_id == project_id,
                Annotation.image_id.in_(assisted_images),
                Annotation.status.in_(("accepted", "auto_accepted")),
            )
        )
    )
    events = list(
        db.scalars(
            select(AnnotationEvent)
            .where(AnnotationEvent.project_id == project_id)
            .order_by(AnnotationEvent.id)
        )
    )
    corrected_ids: set[int] = set()
    rejected_ids: set[int] = set()
    # time spent on each box: the gaps before its own events (pauses over GAP_MAX are ignored,
    # so waiting, breaks and bulk imports do not count)
    spent: dict[int, float] = {}
    prev = None
    for e in events:
        if e.annotation_id is not None and e.data:
            if e.action == "update" and _changed(e.data.get("before"), e.data.get("after")):
                corrected_ids.add(e.annotation_id)
            if e.action == "update":
                before, after = e.data.get("before") or {}, e.data.get("after") or {}
                if before.get("status") == "proposed" and after.get("status") == "rejected":
                    rejected_ids.add(e.annotation_id)
            if prev is not None and e.action in ("create", "update", "delete"):
                gap = (e.created_at - prev.created_at).total_seconds()
                if GAP_MIN <= gap <= GAP_MAX:
                    spent[e.annotation_id] = spent.get(e.annotation_id, 0.0) + gap
        prev = e

    counts = {"drawn": 0, "confirmed": 0, "corrected": 0, "rejected": 0, "auto": 0}
    samples: dict[str, list[float]] = {k: [] for k in counts}
    for a in anns:
        if a.status == "auto_accepted":
            kind = "auto"
        elif a.source == "manual":
            kind = "drawn"
        elif a.id in corrected_ids:
            kind = "corrected"
        else:
            kind = "confirmed"
        counts[kind] += 1
        if kind != "auto" and a.id in spent:
            samples[kind].append(spent[a.id])
    counts["rejected"] = len(rejected_ids)
    samples["rejected"] = [spent[i] for i in rejected_ids if i in spent]

    seconds: dict[str, dict] = {}
    for k, default in ASSUMED_SECONDS.items():
        s = samples[k]
        if k != "auto" and len(s) >= MIN_SAMPLES:
            seconds[k] = {"value": round(median(s), 2), "basis": "measured", "n": len(s)}
        else:
            seconds[k] = {"value": default, "basis": "assumed", "n": len(s)}

    boxes = sum(v for k, v in counts.items() if k != "rejected")
    manual_cost = boxes * seconds["drawn"]["value"]
    actual = sum(counts[k] * seconds[k]["value"] for k in counts)
    return {
        "boxes": boxes,
        "counts": counts,
        "seconds_per_box": seconds,
        "manual_seconds": round(manual_cost, 1),
        "assisted_seconds": round(actual, 1),
        "saved_share": round(1 - actual / manual_cost, 4) if manual_cost else None,
    }

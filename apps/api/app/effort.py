"""Effort-saved meter: what the labeled boxes cost compared with drawing every one by hand.

Each exported-quality box ends in one of four ways:
  drawn      a human drew it
  confirmed  a model suggestion that a human accepted unchanged
  corrected  a model suggestion that a human accepted after moving it or changing its class
  auto       accepted without review (error-controlled)
Only images that went through the assisted route (at least one model-made box) are counted, so
imported or hand-labeled reference images do not dilute the result.
The time per action is the median gap between consecutive logged actions of that kind
(1-60 s gaps only, so bulk imports and breaks are ignored); with too few samples an assumed
default is used and flagged as such.
"""

from __future__ import annotations

from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Annotation, AnnotationEvent, Image

ASSUMED_SECONDS = {"drawn": 8.0, "confirmed": 1.5, "corrected": 5.0, "auto": 0.0}
MIN_SAMPLES = 10
GAP_MIN, GAP_MAX = 1.0, 60.0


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
    gaps: dict[str, list[float]] = {"drawn": [], "confirmed": []}
    prev = None
    for e in events:
        if prev is not None:
            gap = (e.created_at - prev.created_at).total_seconds()
            if GAP_MIN <= gap <= GAP_MAX and e.data:
                after = e.data.get("after") or {}
                if e.action == "create" and after.get("source") == "manual":
                    gaps["drawn"].append(gap)
                elif e.action == "update" and after.get("status") == "accepted":
                    before = e.data.get("before") or {}
                    if before.get("status") == "proposed" and not _changed(before, after):
                        gaps["confirmed"].append(gap)
        if e.action == "update" and e.annotation_id is not None and e.data:
            if _changed(e.data.get("before"), e.data.get("after")):
                corrected_ids.add(e.annotation_id)
        prev = e

    counts = {"drawn": 0, "confirmed": 0, "corrected": 0, "auto": 0}
    for a in anns:
        if a.status == "auto_accepted":
            counts["auto"] += 1
        elif a.source == "manual":
            counts["drawn"] += 1
        elif a.id in corrected_ids:
            counts["corrected"] += 1
        else:
            counts["confirmed"] += 1

    seconds: dict[str, dict] = {}
    for k, default in ASSUMED_SECONDS.items():
        samples = gaps.get(k, [])
        if len(samples) >= MIN_SAMPLES:
            seconds[k] = {
                "value": round(median(samples), 2),
                "basis": "measured",
                "n": len(samples),
            }
        else:
            seconds[k] = {"value": default, "basis": "assumed", "n": len(samples)}
    # a corrected box costs at least as much as a confirmation
    seconds["corrected"]["value"] = max(
        seconds["corrected"]["value"], seconds["confirmed"]["value"]
    )

    total = sum(counts.values())
    manual_cost = total * seconds["drawn"]["value"]
    actual = sum(counts[k] * seconds[k]["value"] for k in counts)
    return {
        "boxes": total,
        "counts": counts,
        "seconds_per_box": seconds,
        "manual_seconds": round(manual_cost, 1),
        "assisted_seconds": round(actual, 1),
        "saved_share": round(1 - actual / manual_cost, 4) if manual_cost else None,
    }

"""Auto-label a project with error control.

1. Calibration: images of the calibration split (human labels = ground truth) are run through
   the detector; each prediction is marked correct or not (same class, IoU >= 0.5).
2. Selection: for the unlabeled pool, Benjamini-Hochberg over conformal p-values picks the
   predictions that may be auto-accepted at the target error level alpha.
3. Routing: selected -> `auto_accepted`; other predictions above `review_threshold` ->
   `proposed` (a human confirms or corrects them); everything else is left for manual work.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import geometry, prediction_cache
from app.conformal import Item, match_predictions, select_confident, suppress_overlaps
from app.model_choice import ModelChoiceError, choose
from app.model_client import ModelClient, ModelUnavailable, Prediction
from app.models import Annotation, AnnotationEvent, Image, Job, LabelClass
from app.storage import Storage

log = logging.getLogger("annopilot.autolabel")

MIN_CALIBRATION_IMAGES = 30
REVIEW_STATUSES = ("accepted",)  # human-confirmed; such images are not re-labeled


class AutoLabelError(Exception):
    pass


def _touch(db: Session, job: Job, **fields) -> None:
    for k, v in fields.items():
        setattr(job, k, v)
    job.updated_at = datetime.now(UTC)
    db.commit()


def _items(preds: list[Prediction]) -> list[Item]:
    return [Item(p.class_name.lower(), p.x, p.y, p.w, p.h, p.score) for p in preds]


def select_pool(
    scores_calib: list[float],
    correct_calib: list[bool],
    scores_pool: list[float],
    alpha: float,
) -> list[bool]:
    """Thin wrapper kept separate so the routing logic is testable without a database."""
    return select_confident(scores_calib, correct_calib, scores_pool, alpha)


def run(
    job_id: int,
    make_session: Callable[[], Session],
    client: ModelClient,
    storage: Storage,
) -> None:
    with make_session() as db:
        job = db.get(Job, job_id)
        assert job is not None
        try:
            _run(db, job, client, storage)
        except (AutoLabelError, ModelUnavailable, ModelChoiceError) as exc:
            db.rollback()
            _touch(db, job, status="failed", message=str(exc))
        except Exception as exc:  # noqa: BLE001 - report any failure to the UI
            log.exception("auto-label job %s failed", job_id)
            db.rollback()
            _touch(db, job, status="failed", message=f"Unexpected error: {exc}")


def _run(db: Session, job: Job, client: ModelClient, storage: Storage) -> None:
    params = job.params or {}
    alpha = float(params["alpha"])
    review_threshold = float(params["review_threshold"])
    calib_split = params["calib_split"]
    project_id = job.project_id

    label_rows = list(
        db.scalars(
            select(LabelClass)
            .where(LabelClass.project_id == project_id)
            .order_by(LabelClass.position, LabelClass.id)
        )
    )
    classes = {c.id: c.name.lower() for c in label_rows}
    class_id_by_name = {n: i for i, n in classes.items()}
    if not classes:
        raise AutoLabelError("The project has no label classes.")
    info = client.info()
    if not info.loaded or not info.model_name:
        raise AutoLabelError("The model service has no model loaded.")
    choice = choose(info, params.get("model", "auto"), [c.name for c in label_rows])
    model_name = choice.name
    cache_key = choice.cache_key

    calib_images = list(
        db.scalars(
            select(Image)
            .where(Image.project_id == project_id, Image.split == calib_split)
            .order_by(Image.id)
        )
    )
    if len(calib_images) < MIN_CALIBRATION_IMAGES:
        raise AutoLabelError(
            f"Need at least {MIN_CALIBRATION_IMAGES} labeled images in the '{calib_split}' split "
            f"for calibration; found {len(calib_images)}."
        )
    labeled_ids = select(Annotation.image_id).where(Annotation.status.in_(REVIEW_STATUSES))
    pool_images = list(
        db.scalars(
            select(Image)
            .where(
                Image.project_id == project_id,
                func.coalesce(Image.split, "") != calib_split,
                Image.id.not_in(labeled_ids),
            )
            .order_by(Image.id)
        )
    )
    if not pool_images:
        raise AutoLabelError("There are no unlabeled images to auto-label.")

    todo = [
        im
        for im in calib_images + pool_images
        if prediction_cache.cached(db, im.id, cache_key) is None
    ]
    _touch(
        db,
        job,
        status="running",
        total=len(todo),
        progress=0,
        message=f"Running the detector on {len(todo)} images",
    )
    for k, im in enumerate(todo, 1):
        prediction_cache.get_predictions(
            db, client, storage, im, cache_key, choice.model_id, choice.labels
        )
        if k % 5 == 0 or k == len(todo):
            _touch(db, job, progress=k)

    def known(preds: list[Prediction]) -> list[Prediction]:
        return suppress_overlaps([p for p in preds if p.class_name.lower() in class_id_by_name])

    # --- calibration -------------------------------------------------------------------
    scores_c: list[float] = []
    correct_c: list[bool] = []
    for im in calib_images:
        gts = [
            Item(classes[a.class_id], a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h)
            for a in db.scalars(
                select(Annotation).where(
                    Annotation.image_id == im.id,
                    Annotation.source == "manual",
                    Annotation.status == "accepted",
                )
            )
        ]
        preds = _items(known(prediction_cache.cached(db, im.id, cache_key) or []))
        scores_c += [p.score or 0.0 for p in preds]
        correct_c += match_predictions(preds, gts)

    # --- selection over the whole pool ---------------------------------------------------
    pool_preds: list[tuple[Image, Prediction]] = []
    for im in pool_images:
        for p in known(prediction_cache.cached(db, im.id, cache_key) or []):
            pool_preds.append((im, p))
    selected = select_pool(scores_c, correct_c, [p.score for _, p in pool_preds], alpha)

    # --- write annotations -------------------------------------------------------------------
    stale = list(
        db.scalars(
            select(Annotation).where(
                Annotation.image_id.in_([im.id for im in pool_images]),
                Annotation.source == "model",
                Annotation.status.in_(("proposed", "auto_accepted")),
            )
        )
    )
    for a in stale:
        db.add(
            AnnotationEvent(
                project_id=project_id,
                image_id=a.image_id,
                annotation_id=a.id,
                action="delete",
                data={"reason": "autolabel_rerun"},
            )
        )
    if stale:
        db.execute(delete(Annotation).where(Annotation.id.in_([a.id for a in stale])))

    created: list[tuple[Annotation, str]] = []
    n_auto = n_review = 0
    for (im, p), is_auto in zip(pool_preds, selected, strict=True):
        if not is_auto and p.score < review_threshold:
            continue
        try:
            x, y, w, h = geometry.clamp_box(p.x, p.y, p.w, p.h, im.width, im.height)
        except geometry.GeometryError:
            continue
        status = "auto_accepted" if is_auto else "proposed"
        n_auto += is_auto
        n_review += not is_auto
        a = Annotation(
            image_id=im.id,
            class_id=class_id_by_name[p.class_name.lower()],
            bbox_x=x,
            bbox_y=y,
            bbox_w=w,
            bbox_h=h,
            source="model",
            status=status,
            score=min(max(p.score, 0.0), 1.0),
            model_name=model_name[:100],
        )
        db.add(a)
        created.append((a, status))
    db.flush()
    for a, status in created:
        db.add(
            AnnotationEvent(
                project_id=project_id,
                image_id=a.image_id,
                annotation_id=a.id,
                action="create",
                data={"after": {"status": status, "score": a.score, "source": "model"}},
            )
        )

    result = {
        "method": "conformal labeling (Benjamini-Hochberg over conformal p-values)",
        "alpha": alpha,
        "review_threshold": review_threshold,
        "model_name": model_name,
        "model_id": choice.model_id,
        "calibration": {
            "split": calib_split,
            "images": len(calib_images),
            "predictions": len(scores_c),
            "correct_share": (sum(correct_c) / len(correct_c)) if correct_c else None,
        },
        "pool": {"images": len(pool_images), "predictions": len(pool_preds)},
        "auto_accepted": n_auto,
        "proposed_for_review": n_review,
        "finished_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
    }
    _touch(
        db,
        job,
        status="done",
        progress=job.total,
        result=result,
        message=f"{n_auto} auto-accepted, {n_review} to review",
    )

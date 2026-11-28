"""Run the detector at most once per image and model; reuse the stored result afterwards."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.model_client import ModelClient, Prediction
from app.models import Image
from app.models import Prediction as PredictionRow
from app.storage import Storage

# Lowest score stored. Conformal calibration needs the low-score boxes too.
CACHE_THRESHOLD = 0.1


def cached(db: Session, image_id: int, model_name: str) -> list[Prediction] | None:
    row = db.scalar(
        select(PredictionRow).where(
            PredictionRow.image_id == image_id, PredictionRow.model_name == model_name
        )
    )
    if row is None:
        return None
    return [Prediction(c, s, x, y, w, h) for c, s, x, y, w, h in row.data]


def get_predictions(
    db: Session,
    client: ModelClient,
    storage: Storage,
    image: Image,
    model_name: str,
    model: str | None = None,
    labels: list[str] | None = None,
) -> list[Prediction]:
    """Predictions at score >= CACHE_THRESHOLD, from the cache when possible.

    `model_name` is the cache key (for open-vocab models it includes the label-set hash).
    """
    hit = cached(db, image.id, model_name)
    if hit is not None:
        return hit
    path = storage.image_path(image.project_id, image.sha256, image.ext)
    _, preds = client.predict(image.filename, path.read_bytes(), CACHE_THRESHOLD, model, labels)
    db.add(
        PredictionRow(
            image_id=image.id,
            model_name=model_name,
            threshold=CACHE_THRESHOLD,
            data=[[p.class_name, p.score, p.x, p.y, p.w, p.h] for p in preds],
        )
    )
    db.commit()
    return preds

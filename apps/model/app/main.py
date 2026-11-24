import io
import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from .detector import Detector
from .weights import resolve_checkpoint

log = logging.getLogger("annopilot.model")

# Order matters: index i here is class_id i in the training COCO export (category id i+1).
DEFAULT_CLASSES = (
    "bottle,cap_lid,can_metal,cup_container,carton_paper,bag_wrapper,cigarette,plastic_misc,other"
)


class BoxOut(BaseModel):
    x: float
    y: float
    w: float
    h: float


class DetectionOut(BaseModel):
    class_index: int
    class_name: str
    score: float
    bbox: BoxOut


class PredictOut(BaseModel):
    model_name: str
    width: int
    height: int
    detections: list[DetectionOut]


class InfoOut(BaseModel):
    loaded: bool
    model_name: str | None
    class_names: list[str]


def load_detector() -> Detector | None:
    wanted = os.environ.get("MODEL_CHECKPOINT", "/models/checkpoint_best_total.pth")
    checkpoint = resolve_checkpoint(
        wanted,
        os.environ.get("MODEL_CHECKPOINT_URL"),
        os.environ.get("MODEL_CHECKPOINT_SHA256"),
    )
    if checkpoint is None:
        log.warning("No checkpoint at %s; /predict will answer 503.", wanted)
        return None
    from .detector import RFDetrDetector

    classes = [c.strip() for c in os.environ.get("MODEL_CLASSES", DEFAULT_CLASSES).split(",")]
    return RFDetrDetector(checkpoint, classes, os.environ.get("MODEL_DEVICE", "cpu"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    if getattr(app.state, "detector", None) is None:  # tests inject their own
        app.state.detector = load_detector()
    yield


app = FastAPI(title="AnnoPilot model service", lifespan=lifespan)


def _detector(request: Request) -> Detector:
    det = getattr(request.app.state, "detector", None)
    if det is None:
        raise HTTPException(503, "No model loaded. Put a checkpoint at MODEL_CHECKPOINT.")
    return det


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/info", response_model=InfoOut)
def info(request: Request) -> InfoOut:
    det = getattr(request.app.state, "detector", None)
    if det is None:
        return InfoOut(loaded=False, model_name=None, class_names=[])
    return InfoOut(loaded=True, model_name=det.name, class_names=list(det.class_names))


@app.post("/predict", response_model=PredictOut)
async def predict(request: Request, file: Annotated[UploadFile, File()], threshold: float = 0.1):
    det = _detector(request)
    data = await file.read()
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(422, "Not a readable image") from exc
    # Annotations live in the displayed (EXIF-rotated) frame; stored bytes are never modified.
    image = ImageOps.exif_transpose(image)
    found = det.predict(image, threshold)
    return PredictOut(
        model_name=det.name,
        width=image.width,
        height=image.height,
        detections=[
            DetectionOut(
                class_index=d.class_index,
                class_name=det.class_names[d.class_index],
                score=d.score,
                bbox=BoxOut(x=d.x, y=d.y, w=d.w, h=d.h),
            )
            for d in found
        ],
    )

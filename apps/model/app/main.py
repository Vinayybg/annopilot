import hashlib
import io
import logging
import os
import threading
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from .detector import Detector
from .weights import resolve_checkpoint

log = logging.getLogger("annopilot.model")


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


class SegmentOut(BaseModel):
    model_name: str
    width: int
    height: int
    bbox: BoxOut
    score: float


class ModelEntry(BaseModel):
    id: str  # "specialist", "generalist" or "open-vocab"
    name: str
    open_vocab: bool
    class_names: list[str]  # empty for open-vocabulary models: they take the labels per request


class InfoOut(BaseModel):
    loaded: bool
    model_name: str | None
    class_names: list[str]
    models: list[ModelEntry] = []


DEFAULT_OPENVOCAB = "google/owlv2-base-patch16-ensemble"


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

    # The class names a trained checkpoint knows are configuration of that checkpoint (set in
    # docker-compose.yml for the shipped one), in training order: index i is class_id i of the
    # training COCO export. Nothing about labels is fixed in the source code.
    classes = [c.strip() for c in os.environ.get("MODEL_CLASSES", "").split(",") if c.strip()]
    if not classes:
        log.warning("MODEL_CLASSES is not set; the trained specialist is disabled.")
        return None
    return RFDetrDetector(checkpoint, classes, os.environ.get("MODEL_DEVICE", "cpu"))


_openvocab_lock = threading.Lock()


def openvocab_id() -> str:
    """Hugging Face id of the open-vocabulary model; an empty OPENVOCAB_MODEL disables it."""
    return os.environ.get("OPENVOCAB_MODEL", DEFAULT_OPENVOCAB).strip()


def get_openvocab(app: FastAPI) -> Detector | None:
    """The open-vocabulary detector, loaded on first use (its weights are several hundred MB)."""
    det = getattr(app.state, "openvocab", None)
    if det is not None or not openvocab_id():
        return det
    with _openvocab_lock:
        det = getattr(app.state, "openvocab", None)
        if det is None:
            from .detector import OwlV2Detector

            try:
                det = OwlV2Detector(openvocab_id(), os.environ.get("MODEL_DEVICE", "cpu"))
            except Exception as exc:  # noqa: BLE001 - e.g. no network for the first download
                log.exception("Could not load the open-vocabulary model")
                detail = f"Open-vocabulary model could not be loaded: {exc}"
                raise HTTPException(503, detail) from exc
            app.state.openvocab = det
    return det


_pointer_lock = threading.Lock()

DEFAULT_SEGMENT = "facebook/sam-vit-base"


def segment_id() -> str:
    """Hugging Face id of the click-to-box model (SAM); an empty SEGMENT_MODEL disables it."""
    return os.environ.get("SEGMENT_MODEL", DEFAULT_SEGMENT).strip()


def get_pointer(app: FastAPI):
    """The click-to-box model, loaded on first use (its weights are several hundred MB)."""
    ptr = getattr(app.state, "pointer", None)
    if ptr is not None or not segment_id():
        return ptr
    with _pointer_lock:
        ptr = getattr(app.state, "pointer", None)
        if ptr is None:
            from .detector import SamPointer

            try:
                ptr = SamPointer(segment_id(), os.environ.get("MODEL_DEVICE", "cpu"))
            except Exception as exc:  # noqa: BLE001 - e.g. no network for the first download
                log.exception("Could not load the click-to-box model")
                raise HTTPException(503, f"Click-to-box model could not be loaded: {exc}") from exc
            app.state.pointer = ptr
    return ptr


_generalist_lock = threading.Lock()


def generalist_size() -> str:
    """RF-DETR size of the COCO generalist; an empty GENERALIST_MODEL disables it."""
    return os.environ.get("GENERALIST_MODEL", "medium").strip().lower()


def get_generalist(app: FastAPI) -> Detector | None:
    """The COCO generalist, loaded on first use (it downloads its weights once)."""
    det = getattr(app.state, "generalist", None)
    if det is not None or not generalist_size():
        return det
    with _generalist_lock:
        det = getattr(app.state, "generalist", None)
        if det is None:
            from .detector import CocoGeneralistDetector

            try:
                device = os.environ.get("MODEL_DEVICE", "cpu")
                det = CocoGeneralistDetector(generalist_size(), device)
            except Exception as exc:  # noqa: BLE001 - e.g. no network for the first download
                log.exception("Could not load the COCO generalist")
                raise HTTPException(503, f"COCO generalist could not be loaded: {exc}") from exc
            app.state.generalist = det
    return det


@asynccontextmanager
async def lifespan(app: FastAPI):
    if getattr(app.state, "detector", None) is None:  # tests inject their own
        app.state.detector = load_detector()
    if not hasattr(app.state, "openvocab"):
        app.state.openvocab = None
    if not hasattr(app.state, "generalist"):
        app.state.generalist = None
    if not hasattr(app.state, "pointer"):
        app.state.pointer = None
    yield


app = FastAPI(title="AnnoPilot model service", lifespan=lifespan)


def _detector(request: Request, model: str) -> Detector:
    if model == "open-vocab":
        det = get_openvocab(request.app)
        if det is None:
            raise HTTPException(503, "The open-vocabulary model is disabled (OPENVOCAB_MODEL).")
        return det
    if model == "generalist":
        det = get_generalist(request.app)
        if det is None:
            raise HTTPException(503, "The COCO generalist is disabled (GENERALIST_MODEL).")
        return det
    if model != "specialist":
        raise HTTPException(422, f"Unknown model '{model}'")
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
    ov = getattr(request.app.state, "openvocab", None)
    models: list[ModelEntry] = []
    if det is not None:
        models.append(
            ModelEntry(
                id="specialist", name=det.name, open_vocab=False, class_names=list(det.class_names)
            )
        )
    if ov is not None or openvocab_id():
        name = ov.name if ov is not None else openvocab_id().rsplit("/", 1)[-1]
        models.append(ModelEntry(id="open-vocab", name=name, open_vocab=True, class_names=[]))
    gen = getattr(request.app.state, "generalist", None)
    if gen is not None or generalist_size():
        name = gen.name if gen is not None else f"rf-detr-{generalist_size()} (COCO, 80 classes)"
        models.append(ModelEntry(id="generalist", name=name, open_vocab=True, class_names=[]))
    if not models:
        return InfoOut(loaded=False, model_name=None, class_names=[])
    return InfoOut(
        loaded=True,
        model_name=det.name if det is not None else models[0].name,
        class_names=list(det.class_names) if det is not None else [],
        models=models,
    )


@app.post("/predict", response_model=PredictOut)
async def predict(
    request: Request,
    file: Annotated[UploadFile, File()],
    threshold: float = 0.1,
    model: str = "specialist",
    labels: Annotated[list[str] | None, Query()] = None,
):
    det = _detector(request, model)
    if det.open_vocab and not labels:
        raise HTTPException(422, "The open-vocabulary model needs at least one label")
    data = await file.read()
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(422, "Not a readable image") from exc
    # Annotations live in the displayed (EXIF-rotated) frame; stored bytes are never modified.
    image = ImageOps.exif_transpose(image)
    found = det.predict(image, threshold, labels if det.open_vocab else None)
    names = list(labels) if det.open_vocab else det.class_names
    return PredictOut(
        model_name=det.name,
        width=image.width,
        height=image.height,
        detections=[
            DetectionOut(
                class_index=d.class_index,
                class_name=names[d.class_index],
                score=d.score,
                bbox=BoxOut(x=d.x, y=d.y, w=d.w, h=d.h),
            )
            for d in found
        ],
    )


@app.post("/segment", response_model=SegmentOut)
async def segment(
    request: Request,
    file: Annotated[UploadFile, File()],
    x: float,
    y: float,
):
    """Tight box around the object at pixel (x, y), in the displayed (EXIF-rotated) frame."""
    ptr = get_pointer(request.app)
    if ptr is None:
        raise HTTPException(503, "Click-to-box is disabled (SEGMENT_MODEL).")
    data = await file.read()
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(422, "Not a readable image") from exc
    image = ImageOps.exif_transpose(image)
    if not (0 <= x < image.width and 0 <= y < image.height):
        raise HTTPException(422, "The point is outside the image")
    found = ptr.box_at(image, x, y, hashlib.sha1(data).hexdigest())
    if found is None:
        raise HTTPException(404, "No object found at this point")
    (bx, by, bw, bh), score = found
    return SegmentOut(
        model_name=ptr.name,
        width=image.width,
        height=image.height,
        bbox=BoxOut(x=bx, y=by, w=bw, h=bh),
        score=score,
    )

"""Detector backends. The service only depends on the small `Detector` protocol."""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Protocol

from PIL import Image


@dataclass(frozen=True)
class Detection:
    class_index: int  # 0-based index into Detector.class_names
    score: float
    x: float
    y: float
    w: float
    h: float


class Detector(Protocol):
    """`class_index` of a detection indexes `labels` when given, else `class_names`."""

    name: str
    class_names: list[str]
    open_vocab: bool

    def predict(
        self, image: Image.Image, threshold: float, labels: list[str] | None = None
    ) -> list[Detection]: ...


class RFDetrDetector:
    """RF-DETR checkpoint trained by scripts/ (Apache-2.0 `rfdetr` package).

    A specialist: it only knows the classes it was trained on, so `labels` is ignored.
    """

    open_vocab = False

    def __init__(self, checkpoint: str, class_names: list[str], device: str = "cpu") -> None:
        # Imported here so tests and tools that never load a model stay lightweight.
        from rfdetr import RFDETRSmall

        # The checkpoint is our own training output, so full unpickling is acceptable.
        self._model = RFDETRSmall.from_checkpoint(checkpoint, trust_checkpoint=True, device=device)
        # The size (Small, Medium, Large) is read from the loaded model, not assumed.
        size = type(self._model).__name__.removeprefix("RFDETR").lower() or "model"
        self.name = f"rf-detr-{size} ({checkpoint.rsplit('/', 1)[-1]})"
        self.class_names = class_names

    def predict(
        self, image: Image.Image, threshold: float, labels: list[str] | None = None
    ) -> list[Detection]:
        det = self._model.predict(image.convert("RGB"), threshold=threshold)
        out: list[Detection] = []
        for (x1, y1, x2, y2), conf, cid in zip(det.xyxy, det.confidence, det.class_id, strict=True):
            cid = int(cid)
            if not 0 <= cid < len(self.class_names):
                continue  # a class the label map does not know about
            out.append(
                Detection(cid, float(conf), float(x1), float(y1), float(x2 - x1), float(y2 - y1))
            )
        out.sort(key=lambda d: -d.score)
        return out


def post_process(processor, outputs, threshold, target_sizes, labels):
    """Turn raw OWLv2 outputs into boxes. `transformers` renamed this method between releases,
    so try the known spellings (processor, its image processor, then the grounded variant)."""
    image_processor = getattr(processor, "image_processor", None)
    for owner in (processor, image_processor):
        fn = getattr(owner, "post_process_object_detection", None)
        if fn is not None:
            return fn(outputs, threshold=threshold, target_sizes=target_sizes)[0]
    fn = getattr(processor, "post_process_grounded_object_detection", None)
    if fn is None:
        raise RuntimeError("This transformers version has no OWLv2 post-processing method")
    return fn(outputs, threshold=threshold, target_sizes=target_sizes, text_labels=[labels])[0]


class OwlV2Detector:
    """Open-vocabulary detector (OWLv2, Apache-2.0, via `transformers`).

    Text prompts are built from the label names the caller passes, so it works for any image
    domain and any label set without training. Scores are on a different scale than a trained
    detector's (usually 0.1-0.5), which is why the API calibrates per model.
    """

    open_vocab = True

    def __init__(self, model_id: str, device: str = "cpu") -> None:
        import torch
        from transformers import Owlv2ForObjectDetection, Owlv2Processor

        self._torch = torch
        self._device = device
        self._processor = Owlv2Processor.from_pretrained(model_id)
        self._model = Owlv2ForObjectDetection.from_pretrained(model_id).to(device).eval()
        self.name = model_id.rsplit("/", 1)[-1]
        self.class_names: list[str] = []  # defined per request by the labels

    @staticmethod
    def prompt(label: str) -> str:
        return f"a photo of a {label.replace('_', ' ').strip()}"

    def predict(
        self, image: Image.Image, threshold: float, labels: list[str] | None = None
    ) -> list[Detection]:
        if not labels:
            return []
        torch = self._torch
        image = image.convert("RGB")
        inputs = self._processor(
            text=[[self.prompt(label) for label in labels]], images=image, return_tensors="pt"
        ).to(self._device)
        with torch.no_grad():
            outputs = self._model(**inputs)
        # OWLv2 pads the image to a square (bottom/right), so boxes come back in that frame.
        side = max(image.size)
        res = post_process(
            self._processor, outputs, threshold, torch.tensor([[side, side]]), labels
        )
        out: list[Detection] = []
        for box, score, cid in zip(res["boxes"], res["scores"], res["labels"], strict=True):
            cid = labels.index(cid) if isinstance(cid, str) else int(cid)
            x1, y1, x2, y2 = (float(v) for v in box)
            x1, y1 = max(0.0, x1), max(0.0, y1)
            x2, y2 = min(float(image.width), x2), min(float(image.height), y2)
            if x2 - x1 < 1 or y2 - y1 < 1:
                continue
            out.append(Detection(cid, float(score), x1, y1, x2 - x1, y2 - y1))
        out.sort(key=lambda d: -d.score)
        return out


class CocoGeneralistDetector:
    """RF-DETR pretrained on COCO (Apache-2.0 weights): 80 everyday classes, fast on CPU.

    It takes the project's labels like the open-vocabulary model does, but only answers for
    labels that name a COCO class (`coco_labels.to_coco`); other labels are never returned.
    """

    open_vocab = True
    class_names: list[str] = []

    def __init__(self, size: str = "medium", device: str = "cpu") -> None:
        import rfdetr
        from rfdetr.assets.coco_classes import COCO_CLASSES

        cls = getattr(rfdetr, f"RFDETR{size.capitalize()}")
        self._model = cls(device=device)  # downloads the COCO weights on first use
        self._coco = COCO_CLASSES
        self.name = f"rf-detr-{size} (COCO, 80 classes)"

    def predict(
        self, image: Image.Image, threshold: float, labels: list[str] | None = None
    ) -> list[Detection]:
        from .coco_labels import to_coco

        index: dict[str, int] = {}
        for i, label in enumerate(labels or []):
            name = to_coco(label)
            if name is not None:
                index.setdefault(name, i)
        if not index:
            return []
        det = self._model.predict(image.convert("RGB"), threshold=threshold)
        out: list[Detection] = []
        for (x1, y1, x2, y2), conf, cid in zip(det.xyxy, det.confidence, det.class_id, strict=True):
            i = index.get(self._coco.get(int(cid), ""))
            if i is not None:
                box = (float(x1), float(y1), float(x2 - x1), float(y2 - y1))
                out.append(Detection(i, float(conf), *box))
        out.sort(key=lambda d: -d.score)
        return out


def mask_box(mask) -> tuple[float, float, float, float] | None:
    """Tight box (x, y, w, h) around the True pixels of a 2-D mask, or None if it is empty."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    rows = np.flatnonzero(m.any(axis=1))
    cols = np.flatnonzero(m.any(axis=0))
    if rows.size == 0 or cols.size == 0:
        return None
    x1, x2 = int(cols[0]), int(cols[-1]) + 1
    y1, y2 = int(rows[0]), int(rows[-1]) + 1
    return float(x1), float(y1), float(x2 - x1), float(y2 - y1)


class SamPointer:
    """Segment Anything (Apache-2.0): one click on an object gives a tight box around it.

    SAM turns a point into masks; the box of the best-scoring mask is returned. The expensive
    image embedding is kept for the last few images, so further clicks on the same image are fast.
    """

    CACHE_SIZE = 4

    def __init__(self, model_id: str, device: str = "cpu") -> None:
        import torch
        from transformers import SamModel, SamProcessor

        self._torch = torch
        self._device = device
        self._processor = SamProcessor.from_pretrained(model_id)
        self._model = SamModel.from_pretrained(model_id).to(device).eval()
        self.name = model_id.rsplit("/", 1)[-1]
        self._embeddings: OrderedDict[str, object] = OrderedDict()
        self._lock = threading.Lock()

    def box_at(
        self, image: Image.Image, x: float, y: float, key: str
    ) -> tuple[tuple[float, float, float, float], float] | None:
        """((x, y, w, h), predicted mask quality) of the object at pixel (x, y), or None."""
        torch = self._torch
        image = image.convert("RGB")
        with self._lock:
            inputs = self._processor(
                image, input_points=[[[float(x), float(y)]]], return_tensors="pt"
            ).to(self._device)
            emb = self._embeddings.get(key)
            if emb is None:
                with torch.no_grad():
                    emb = self._model.get_image_embeddings(inputs["pixel_values"])
                self._embeddings[key] = emb
                while len(self._embeddings) > self.CACHE_SIZE:
                    self._embeddings.popitem(last=False)
            else:
                self._embeddings.move_to_end(key)
            inputs.pop("pixel_values", None)
            inputs["image_embeddings"] = emb
            with torch.no_grad():
                out = self._model(**inputs, multimask_output=True)
            masks = self._processor.image_processor.post_process_masks(
                out.pred_masks.cpu(),
                inputs["original_sizes"].cpu(),
                inputs["reshaped_input_sizes"].cpu(),
            )[0]
            quality = out.iou_scores.cpu()[0, 0]
            best = int(quality.argmax())
            box = mask_box(masks[0, best].numpy())
        if box is None:
            return None
        return box, float(quality[best])

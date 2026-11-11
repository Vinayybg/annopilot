"""Detector backends. The service only depends on the small `Detector` protocol."""

from __future__ import annotations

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
    name: str
    class_names: list[str]

    def predict(self, image: Image.Image, threshold: float) -> list[Detection]: ...


class RFDetrDetector:
    """RF-DETR checkpoint trained by scripts/ (Apache-2.0 `rfdetr` package)."""

    def __init__(self, checkpoint: str, class_names: list[str], device: str = "cpu") -> None:
        # Imported here so tests and tools that never load a model stay lightweight.
        from rfdetr import RFDETRSmall

        # The checkpoint is our own training output, so full unpickling is acceptable.
        self._model = RFDETRSmall.from_checkpoint(checkpoint, trust_checkpoint=True, device=device)
        self.name = f"rf-detr-small ({checkpoint.rsplit('/', 1)[-1]})"
        self.class_names = class_names

    def predict(self, image: Image.Image, threshold: float) -> list[Detection]:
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

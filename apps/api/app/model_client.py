"""Thin HTTP client for the model service (apps/model)."""

from dataclasses import dataclass, field

import httpx

from app.config import get_settings


class ModelUnavailable(Exception):
    """The model service is down or has no model loaded."""


class NoObjectFound(Exception):
    """The click-to-box model found no object at the clicked point."""


@dataclass(frozen=True)
class Prediction:
    class_name: str
    score: float
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class ModelEntry:
    id: str  # "specialist" | "open-vocab"
    name: str
    open_vocab: bool


@dataclass(frozen=True)
class ModelInfo:
    loaded: bool
    model_name: str | None
    class_names: list[str]
    models: list[ModelEntry] = field(default_factory=list)


class ModelClient:
    def __init__(self, base_url: str, timeout: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def info(self) -> ModelInfo:
        try:
            r = httpx.get(f"{self.base_url}/info", timeout=5.0)
            r.raise_for_status()
        except httpx.HTTPError:
            return ModelInfo(False, None, [])
        body = r.json()
        models = [ModelEntry(m["id"], m["name"], m["open_vocab"]) for m in body.get("models", [])]
        return ModelInfo(body["loaded"], body["model_name"], body["class_names"], models)

    def predict(
        self,
        filename: str,
        data: bytes,
        threshold: float,
        model: str | None = None,
        labels: list[str] | None = None,
    ) -> tuple[str, list[Prediction]]:
        params: dict = {"threshold": threshold}
        if model is not None:
            params["model"] = model
        if labels:
            params["labels"] = labels
        try:
            r = httpx.post(
                f"{self.base_url}/predict",
                params=params,
                files={"file": (filename, data)},
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise ModelUnavailable("The model service is not reachable") from exc
        if r.status_code == 503:
            raise ModelUnavailable(r.json().get("detail", "No model loaded"))
        if r.status_code != 200:
            raise ModelUnavailable(f"The model service failed ({r.status_code})")
        body = r.json()
        preds = [
            Prediction(
                d["class_name"],
                d["score"],
                d["bbox"]["x"],
                d["bbox"]["y"],
                d["bbox"]["w"],
                d["bbox"]["h"],
            )
            for d in body["detections"]
        ]
        return body["model_name"], preds

    def segment(
        self, filename: str, data: bytes, x: float, y: float
    ) -> tuple[str, tuple[float, float, float, float], float]:
        """Box (x, y, w, h) around the object at pixel (x, y): (model name, box, quality)."""
        try:
            r = httpx.post(
                f"{self.base_url}/segment",
                params={"x": x, "y": y},
                files={"file": (filename, data)},
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise ModelUnavailable("The model service is not reachable") from exc
        if r.status_code == 404:
            raise NoObjectFound()
        if r.status_code == 503:
            raise ModelUnavailable(r.json().get("detail", "Click-to-box is not available"))
        if r.status_code != 200:
            raise ModelUnavailable(f"The model service failed ({r.status_code})")
        body = r.json()
        b = body["bbox"]
        return body["model_name"], (b["x"], b["y"], b["w"], b["h"]), body["score"]


def get_model_client() -> ModelClient:
    return ModelClient(get_settings().model_url)

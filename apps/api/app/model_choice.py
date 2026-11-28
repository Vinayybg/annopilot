"""Pick which detector serves a project and which labels it is asked for.

- `specialist`: a trained detector; only knows its own classes.
- `open-vocab`: an open-vocabulary detector; the project's label names are its text prompts,
  so it works for any image domain and any user-defined label.
- `generalist`: RF-DETR pretrained on COCO; fast, knows 80 everyday classes (car, person, ...).
- `auto` (default): the specialist when it knows every label of the project, else the generalist
  when every label is a COCO class, else open-vocab.

Predictions are cached per image and per *cache key*. For open-vocab the key includes a hash
of the label set, because changing the labels changes what the model is asked for.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.coco_labels import covers
from app.model_client import ModelInfo


class ModelChoiceError(Exception):
    pass


@dataclass(frozen=True)
class Choice:
    model_id: str | None  # None: an older model service without model selection
    name: str  # shown to the user and stored on annotations
    cache_key: str
    labels: list[str] | None  # sent to open-vocab models only


def label_hash(labels: list[str]) -> str:
    joined = "\n".join(sorted({label.strip().lower() for label in labels}))
    return hashlib.sha1(joined.encode()).hexdigest()[:10]


def choose(info: ModelInfo, requested: str, labels: list[str]) -> Choice:
    if not info.loaded or not info.model_name:
        raise ModelChoiceError("No model is available")
    if not info.models:  # model service without model selection: behave as before
        return Choice(None, info.model_name, info.model_name, None)
    entries = {m.id: m for m in info.models}
    spec, ov = entries.get("specialist"), entries.get("open-vocab")
    gen = entries.get("generalist")

    if requested == "auto":
        known = {c.lower() for c in info.class_names}
        if spec is not None and labels and all(label.lower() in known for label in labels):
            requested = "specialist"
        elif gen is not None and covers(labels):
            requested = "generalist"  # every label is an everyday COCO class: fast and accurate
        elif ov is not None:
            requested = "open-vocab"
        elif spec is not None:
            requested = "specialist"
        else:
            raise ModelChoiceError("No model is available")

    if requested == "specialist":
        if spec is None:
            raise ModelChoiceError("The specialist model is not loaded")
        return Choice("specialist", spec.name, spec.name, None)
    if requested == "generalist":
        if gen is None:
            raise ModelChoiceError("The COCO generalist is not available")
        if not labels:
            raise ModelChoiceError("Add at least one label class before using this model")
        return Choice("generalist", gen.name, f"{gen.name}|{label_hash(labels)}", list(labels))
    if requested == "open-vocab":
        if ov is None:
            raise ModelChoiceError("The open-vocabulary model is not available")
        if not labels:
            raise ModelChoiceError("Add at least one label class before using this model")
        return Choice("open-vocab", ov.name, f"{ov.name}|{label_hash(labels)}", list(labels))
    raise ModelChoiceError(f"Unknown model '{requested}'")

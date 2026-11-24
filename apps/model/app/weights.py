"""Find the model weights, downloading them on first start if a URL is configured.

A fresh clone of the repository has no weights (they are too large for Git). The model service
looks for the file at MODEL_CHECKPOINT; if it is missing and MODEL_CHECKPOINT_URL is set, it
downloads the file once into the writable cache volume and checks its SHA-256 if
MODEL_CHECKPOINT_SHA256 is set.
"""

from __future__ import annotations

import hashlib
import logging
import os
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

log = logging.getLogger("annopilot.model")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_checkpoint(
    checkpoint: str, url: str | None, sha256: str | None, cache_dir: str = "/cache/weights"
) -> str | None:
    """Path of a usable checkpoint, or None if there is none and none can be downloaded."""
    if os.path.exists(checkpoint):
        return checkpoint
    if not url:
        return None
    name = Path(urlparse(url).path).name or "checkpoint.pth"
    target = Path(cache_dir) / name
    if target.exists() and (not sha256 or _sha256(target) == sha256.lower()):
        return str(target)
    log.info("Downloading model weights from %s", url)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    try:
        urllib.request.urlretrieve(url, part)  # noqa: S310 (URL comes from the operator's config)
        if sha256 and _sha256(part) != sha256.lower():
            raise ValueError("Downloaded weights do not match MODEL_CHECKPOINT_SHA256")
        os.replace(part, target)
    except Exception as exc:  # network down, wrong URL, bad checksum: start without a model
        log.error("Could not get model weights: %s", exc)
        part.unlink(missing_ok=True)
        return None
    return str(target)

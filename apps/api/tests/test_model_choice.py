import pytest

from app.model_choice import ModelChoiceError, choose
from app.model_client import ModelEntry, ModelInfo

SPEC = ModelEntry("specialist", "rf-detr-small", False)
GEN = ModelEntry("generalist", "rf-detr-medium (COCO)", True)
OV = ModelEntry("open-vocab", "owlv2", True)
CLASSES = ["bottle", "cap_lid"]


def info(*entries):
    return ModelInfo(True, "x", CLASSES, list(entries))


def test_auto_prefers_specialist_when_it_knows_all_labels():
    assert choose(info(SPEC, GEN, OV), "auto", ["bottle"]).model_id == "specialist"


def test_auto_uses_generalist_for_everyday_labels():
    c = choose(info(SPEC, GEN, OV), "auto", ["car", "person"])
    assert c.model_id == "generalist"
    assert c.labels == ["car", "person"]


def test_auto_falls_back_to_open_vocab_for_other_labels():
    assert choose(info(SPEC, GEN, OV), "auto", ["car", "crack"]).model_id == "open-vocab"


def test_auto_without_generalist_is_unchanged():
    assert choose(info(SPEC, OV), "auto", ["car"]).model_id == "open-vocab"


def test_generalist_cache_key_depends_on_labels():
    a = choose(info(GEN), "generalist", ["car"])
    b = choose(info(GEN), "generalist", ["car", "person"])
    assert a.cache_key != b.cache_key


def test_generalist_errors():
    with pytest.raises(ModelChoiceError):
        choose(info(SPEC), "generalist", ["car"])
    with pytest.raises(ModelChoiceError):
        choose(info(GEN), "generalist", [])

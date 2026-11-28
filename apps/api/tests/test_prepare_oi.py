"""Tests for the Open Images second-domain script (selection and COCO building; no network)."""

import importlib.util
import io
from pathlib import Path

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "prepare_oi.py"
spec = importlib.util.spec_from_file_location("prepare_oi", SCRIPT)
oi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oi)


def test_jpeg_size_reads_the_header():
    buf = io.BytesIO()
    Image.new("RGB", (123, 45)).save(buf, "JPEG")
    assert oi.jpeg_size(buf.getvalue()) == (123, 45)
    assert oi.jpeg_size(b"not a jpeg") is None


def fake():
    boxes = {
        "a": [("/m/1", 0.1, 0.5, 0.2, 0.6)],
        "b": [("/m/1", 0.0, 1.0, 0.0, 1.0), ("/m/2", 0.2, 0.4, 0.2, 0.4)],
        "c": [("/m/2", 0.0, 0.5, 0.0, 0.5)],
        "d": [("/m/2", 0.0, 0.5, 0.0, 0.5)],  # rotated image: must be skipped
        "e": [("/m/2", 0.0, 0.001, 0.0, 0.001)],  # too small once scaled
    }
    info = {k: {"Rotation": "0.0"} for k in "abce"} | {"d": {"Rotation": "90.0"}}
    return boxes, info, {"/m/1": "Cat", "/m/2": "Dog"}


def test_selection_skips_rotated_images_and_is_reproducible():
    boxes, info, label_of = fake()
    one = oi.select_images(boxes, info, label_of, per_class=2, seed=3)
    two = oi.select_images(boxes, info, label_of, per_class=2, seed=3)
    assert one == two
    assert "d" not in one
    assert len(set(one)) == len(one)  # an image is never chosen twice


def test_split_is_complete_and_has_both_parts():
    ids = [f"i{k}" for k in range(30)]
    s = oi.split_images(ids, seed=0)
    assert set(s) == set(ids)
    assert sorted(set(s.values())) == ["calib", "test"]
    assert list(s.values()).count("calib") == 10


def test_coco_boxes_are_in_pixels_and_tiny_boxes_dropped():
    boxes, info, label_of = fake()
    sizes = {k: (200, 100) for k in "abce"}
    split = {k: "test" for k in "abce"}
    coco = oi.build_coco(list("abce"), sizes, boxes, label_of, split)
    assert [c["name"] for c in coco["categories"]] == ["cat", "dog"]
    first = [a for a in coco["annotations"] if a["image_id"] == 1][0]
    assert first["bbox"] == [20.0, 20.0, 80.0, 40.0]  # (0.1..0.5)x200, (0.2..0.6)x100
    assert all(a["bbox"][2] >= 2 and a["bbox"][3] >= 2 for a in coco["annotations"])
    assert len(coco["annotations"]) == 4  # image e's box is dropped

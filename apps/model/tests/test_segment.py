import numpy as np
from fastapi.testclient import TestClient
from test_predict import png

from app.detector import mask_box
from app.main import app


class FakePointer:
    name = "fake-sam"

    def __init__(self):
        self.calls = []

    def box_at(self, image, x, y, key):
        self.calls.append((image.size, x, y, key))
        if x < 5:
            return None
        return (10.0, 20.0, 30.0, 40.0), 0.95


def test_mask_box_is_the_tight_box_of_the_true_pixels():
    mask = np.zeros((10, 20), dtype=bool)
    mask[2:5, 3:9] = True
    assert mask_box(mask) == (3.0, 2.0, 6.0, 3.0)


def test_mask_box_of_an_empty_mask_is_none():
    assert mask_box(np.zeros((4, 4), dtype=bool)) is None


def test_segment_returns_the_box_of_the_clicked_object(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "")
    app.state.detector = None
    app.state.pointer = fake = FakePointer()
    with TestClient(app) as c:
        r = c.post("/segment?x=50&y=20", files={"file": ("a.png", png(), "image/png")})
        assert r.status_code == 200
        body = r.json()
        assert body["bbox"] == {"x": 10.0, "y": 20.0, "w": 30.0, "h": 40.0}
        assert body["model_name"] == "fake-sam"
        assert fake.calls[0][1:3] == (50.0, 20.0)
    app.state.pointer = None


def test_segment_rejects_a_point_outside_the_image(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "")
    app.state.detector = None
    app.state.pointer = FakePointer()
    with TestClient(app) as c:
        files = {"file": ("a.png", png(), "image/png")}
        assert c.post("/segment?x=9999&y=5", files=files).status_code == 422
        assert c.post("/segment?x=-1&y=5", files=files).status_code == 422
    app.state.pointer = None


def test_segment_without_an_object_answers_404(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "")
    app.state.detector = None
    app.state.pointer = FakePointer()
    with TestClient(app) as c:
        r = c.post("/segment?x=1&y=5", files={"file": ("a.png", png(), "image/png")})
        assert r.status_code == 404
    app.state.pointer = None


def test_segment_disabled_answers_503(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "")
    monkeypatch.setenv("SEGMENT_MODEL", "")
    app.state.detector = None
    app.state.pointer = None
    with TestClient(app) as c:
        r = c.post("/segment?x=1&y=5", files={"file": ("a.png", png(), "image/png")})
        assert r.status_code == 503

import pytest
from fastapi.testclient import TestClient
from test_predict import png

from app.coco_labels import covers, to_coco
from app.detector import Detection
from app.main import app


class FakeGeneralist:
    name = "fake-coco"
    class_names: list[str] = []
    open_vocab = True

    def predict(self, image, threshold, labels=None):
        return [Detection(0, 0.9, 1, 2, 3, 4)]


@pytest.mark.parametrize(
    ("label", "coco"),
    [
        ("car", "car"),
        ("Cars", "car"),
        ("traffic_light", "traffic light"),
        ("people", "person"),
        ("bike", "bicycle"),
        ("sofa", "couch"),
        ("Teddy-Bear", "teddy bear"),
        ("crack", None),
        ("cap_lid", None),
    ],
)
def test_labels_map_to_coco(label, coco):
    assert to_coco(label) == coco


def test_covers_needs_every_label():
    assert covers(["car", "person"])
    assert not covers(["car", "crack"])
    assert not covers([])


def test_generalist_is_listed_and_serves_predictions(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "medium")
    app.state.detector = None
    app.state.generalist = FakeGeneralist()
    with TestClient(app) as c:
        info = c.get("/info").json()
        assert [m["id"] for m in info["models"]] == ["generalist"]
        r = c.post(
            "/predict?model=generalist&labels=car&labels=person",
            files={"file": ("a.png", png(), "image/png")},
        )
        assert r.status_code == 200
        assert r.json()["detections"][0]["class_name"] == "car"
    app.state.generalist = None


def test_generalist_disabled_answers_503(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")
    monkeypatch.setenv("GENERALIST_MODEL", "")
    app.state.detector = None
    app.state.generalist = None
    with TestClient(app) as c:
        files = {"file": ("a.png", png(), "image/png")}
        r = c.post("/predict?model=generalist&labels=car", files=files)
        assert r.status_code == 503

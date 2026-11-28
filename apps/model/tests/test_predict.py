import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.detector import Detection
from app.main import app


class FakeDetector:
    name = "fake"
    class_names = ["bottle", "can_metal"]
    open_vocab = False

    def __init__(self):
        self.seen_size = None

    def predict(self, image, threshold, labels=None):
        self.seen_size = image.size
        return [Detection(1, 0.9, 10, 20, 30, 40), Detection(0, 0.3, 1, 2, 3, 4)][
            : 2 if threshold < 0.5 else 1
        ]


class FakeOpenVocab:
    name = "fake-owl"
    class_names: list[str] = []
    open_vocab = True

    def __init__(self):
        self.seen_labels = None

    def predict(self, image, threshold, labels=None):
        self.seen_labels = labels
        return [Detection(len(labels) - 1, 0.4, 5, 6, 7, 8)]


def png(w=64, h=32, exif_orientation=None):
    img = Image.new("RGB", (w, h), (10, 20, 30))
    buf = io.BytesIO()
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        img.save(buf, "JPEG", exif=exif)
    else:
        img.save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def no_openvocab_by_default(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "")  # tests never download a model
    monkeypatch.setenv("GENERALIST_MODEL", "")


@pytest.fixture
def client():
    app.state.detector = FakeDetector()
    with TestClient(app) as c:
        yield c
    app.state.detector = None


@pytest.fixture
def client_ov(monkeypatch):
    monkeypatch.setenv("OPENVOCAB_MODEL", "org/fake-owl")
    app.state.detector = FakeDetector()
    app.state.openvocab = FakeOpenVocab()
    with TestClient(app) as c:
        yield c
    app.state.detector = None
    app.state.openvocab = None


def test_info_and_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    info = client.get("/info").json()
    assert info["loaded"] is True and info["model_name"] == "fake"
    assert info["class_names"] == ["bottle", "can_metal"]
    assert [m["id"] for m in info["models"]] == ["specialist"]


def test_info_lists_the_open_vocabulary_model(client_ov):
    models = {m["id"]: m for m in client_ov.get("/info").json()["models"]}
    assert models["open-vocab"] == {
        "id": "open-vocab",
        "name": "fake-owl",
        "open_vocab": True,
        "class_names": [],
    }


def test_open_vocab_uses_the_labels_of_the_request(client_ov):
    files = {"file": ("a.png", png(), "image/png")}
    r = client_ov.post("/predict?model=open-vocab&labels=cat&labels=red%20car", files=files)
    assert r.status_code == 200
    body = r.json()
    assert body["model_name"] == "fake-owl"
    assert body["detections"][0]["class_name"] == "red car"  # index 1 of the request's labels
    assert client_ov.app.state.openvocab.seen_labels == ["cat", "red car"]


def test_open_vocab_needs_labels(client_ov):
    r = client_ov.post("/predict?model=open-vocab", files={"file": ("a.png", png(), "image/png")})
    assert r.status_code == 422


def test_open_vocab_disabled_is_503(client):
    r = client.post(
        "/predict?model=open-vocab&labels=cat", files={"file": ("a.png", png(), "image/png")}
    )
    assert r.status_code == 503


def test_unknown_model_is_422(client):
    r = client.post("/predict?model=nope", files={"file": ("a.png", png(), "image/png")})
    assert r.status_code == 422


def test_predict_returns_named_boxes(client):
    r = client.post("/predict", files={"file": ("a.png", png(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert (body["width"], body["height"]) == (64, 32)
    assert body["detections"][0] == {
        "class_index": 1,
        "class_name": "can_metal",
        "score": 0.9,
        "bbox": {"x": 10, "y": 20, "w": 30, "h": 40},
    }


def test_threshold_is_passed_through(client):
    r = client.post("/predict?threshold=0.6", files={"file": ("a.png", png(), "image/png")})
    assert len(r.json()["detections"]) == 1


def test_exif_rotation_is_applied(client):
    # Orientation 6 = rotate 90 degrees; a 64x32 frame is displayed as 32x64.
    r = client.post(
        "/predict", files={"file": ("a.jpg", png(64, 32, exif_orientation=6), "image/jpeg")}
    )
    body = r.json()
    assert (body["width"], body["height"]) == (32, 64)
    assert client.app.state.detector.seen_size == (32, 64)


def test_bad_image_is_422(client):
    r = client.post("/predict", files={"file": ("a.png", b"nope", "image/png")})
    assert r.status_code == 422


def test_no_model_is_503():
    app.state.detector = None
    with TestClient(app) as c:
        # lifespan tries to load; no checkpoint exists in tests
        assert c.get("/info").json()["loaded"] is False
        r = c.post("/predict", files={"file": ("a.png", png(), "image/png")})
        assert r.status_code == 503

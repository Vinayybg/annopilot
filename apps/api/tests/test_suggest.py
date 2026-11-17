import io

import pytest
from PIL import Image

from app.main import app
from app.model_client import ModelInfo, ModelUnavailable, Prediction, get_model_client


def setup_image(client, name="p", w=200, h=100):
    pid = client.post("/api/projects", json={"name": name}).json()["id"]
    cid = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()["id"]
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (9, 9, 9)).save(buf, "PNG")
    r = client.post(
        f"/api/projects/{pid}/images", files=[("files", ("a.png", buf.getvalue(), "image/png"))]
    )
    return pid, cid, r.json()["uploaded"][0]["id"]


class FakeModel:
    def __init__(self, preds=None, info=None, error=None, name="fake-model"):
        self.preds = preds or []
        self.name = name
        self._info = info or ModelInfo(True, name, ["bottle", "can_metal"])
        self.error = error
        self.calls = []

    def info(self):
        return self._info

    def predict(self, filename, data, threshold):
        self.calls.append((filename, len(data), threshold))
        if self.error:
            raise ModelUnavailable(self.error)
        return self.name, self.preds


@pytest.fixture
def use_model():
    def _use(fake):
        app.dependency_overrides[get_model_client] = lambda: fake
        return fake

    yield _use
    app.dependency_overrides.pop(get_model_client, None)


def test_suggest_stores_proposed_boxes(client, use_model):
    _, cid, iid = setup_image(client)
    fake = use_model(
        FakeModel(
            [Prediction("bottle", 0.91, 10, 10, 50, 30), Prediction("can_metal", 0.5, 1, 1, 9, 9)]
        )
    )
    r = client.post(f"/api/images/{iid}/suggest?threshold=0.2")
    assert r.status_code == 200
    body = r.json()
    assert fake.calls[0][2] == 0.1  # the cache always asks for the low threshold
    assert body["unmapped"] == {"can_metal": 1}  # project has no can_metal class
    [a] = body["created"]
    assert (a["class_id"], a["source"], a["status"], a["score"]) == (cid, "model", "proposed", 0.91)
    assert a["model_name"] == "fake-model"
    assert client.get(f"/api/images/{iid}/annotations").json()[0]["id"] == a["id"]


def test_suggest_replaces_old_proposals_but_keeps_reviewed(client, use_model):
    pid, cid, iid = setup_image(client)
    manual = client.post(
        f"/api/images/{iid}/annotations",
        json={"class_id": cid, "bbox": {"x": 1, "y": 1, "w": 5, "h": 5}},
    ).json()
    use_model(FakeModel([Prediction("bottle", 0.9, 10, 10, 20, 20)]))
    first = client.post(f"/api/images/{iid}/suggest").json()["created"][0]
    # accept the first proposal; it must survive the next run
    client.patch(f"/api/annotations/{first['id']}", json={"status": "accepted"})
    use_model(FakeModel([Prediction("bottle", 0.8, 30, 30, 20, 20)], name="fake-model-2"))
    client.post(f"/api/images/{iid}/suggest")
    client.post(f"/api/images/{iid}/suggest")  # a repeat must not pile up proposals
    rows = client.get(f"/api/images/{iid}/annotations").json()
    assert sorted((r["status"], r["source"]) for r in rows) == [
        ("accepted", "manual"),
        ("accepted", "model"),
        ("proposed", "model"),
    ]
    assert manual["id"] in [r["id"] for r in rows]


def test_suggest_clips_to_image_and_skips_degenerate(client, use_model):
    _, _, iid = setup_image(client, w=200, h=100)
    use_model(
        FakeModel(
            [
                Prediction("bottle", 0.9, 150, 50, 100, 100),
                Prediction("bottle", 0.9, 500, 5, 10, 10),
            ]
        )
    )
    created = client.post(f"/api/images/{iid}/suggest").json()["created"]
    assert [c["bbox"] for c in created] == [{"x": 150, "y": 50, "w": 50, "h": 50}]


def test_suggest_logs_events(client, use_model):
    pid, _, iid = setup_image(client)
    use_model(FakeModel([Prediction("bottle", 0.9, 10, 10, 20, 20)]))
    client.post(f"/api/images/{iid}/suggest")
    actions = [e["action"] for e in client.get(f"/api/projects/{pid}/events").json()]
    assert actions == ["create"]


def test_model_down_is_503(client, use_model):
    _, _, iid = setup_image(client)
    use_model(FakeModel(error="The model service is not reachable"))
    r = client.post(f"/api/images/{iid}/suggest")
    assert r.status_code == 503
    assert "not reachable" in r.json()["detail"]


def test_suggest_unknown_image_404(client, use_model):
    use_model(FakeModel())
    assert client.post("/api/images/999/suggest").status_code == 404


def test_import_model_classes_adds_only_missing(client, use_model):
    pid, _, _ = setup_image(client)  # project already has "bottle"
    use_model(FakeModel())
    r = client.post(f"/api/projects/{pid}/classes/from-model")
    assert r.status_code == 200
    assert [c["name"] for c in r.json()] == ["bottle", "can_metal"]
    again = client.post(f"/api/projects/{pid}/classes/from-model").json()
    assert len(again) == 2


def test_import_classes_without_model_is_503(client, use_model):
    pid, _, _ = setup_image(client)
    use_model(FakeModel(info=ModelInfo(False, None, [])))
    assert client.post(f"/api/projects/{pid}/classes/from-model").status_code == 503


def test_model_info_endpoint(client, use_model):
    use_model(FakeModel())
    assert client.get("/api/model/info").json() == {
        "loaded": True,
        "model_name": "fake-model",
        "class_names": ["bottle", "can_metal"],
    }


def test_second_suggest_uses_the_cache_not_the_model(client, use_model):
    _, _, iid = setup_image(client)
    fake = use_model(FakeModel([Prediction("bottle", 0.9, 10, 10, 20, 20)]))
    client.post(f"/api/images/{iid}/suggest")
    client.post(f"/api/images/{iid}/suggest?threshold=0.5")
    assert len(fake.calls) == 1
    rows = client.get(f"/api/images/{iid}/annotations").json()
    assert len(rows) == 1  # re-suggest replaced the proposal rather than adding another

import pytest
from test_suggest import setup_image

from app.main import app
from app.model_client import ModelInfo, ModelUnavailable, NoObjectFound, get_model_client


class FakePointer:
    def __init__(self, box=(20.0, 10.0, 50.0, 40.0), error=None):
        self.box = box
        self.error = error
        self.calls = []

    def info(self):
        return ModelInfo(True, "fake", ["bottle"])

    def segment(self, filename, data, x, y):
        self.calls.append((filename, x, y))
        if self.error:
            raise self.error
        return "fake-sam", self.box, 0.93


@pytest.fixture
def use_pointer():
    def _use(fake):
        app.dependency_overrides[get_model_client] = lambda: fake
        return fake

    yield _use
    app.dependency_overrides.pop(get_model_client, None)


def test_point_box_returns_the_box_and_stores_nothing(client, use_pointer):
    _, _, iid = setup_image(client, w=200, h=100)
    fake = use_pointer(FakePointer())
    r = client.post(f"/api/images/{iid}/point-box", json={"x": 40, "y": 30})
    assert r.status_code == 200
    body = r.json()
    assert body["bbox"] == {"x": 20.0, "y": 10.0, "w": 50.0, "h": 40.0}
    assert body["model_name"] == "fake-sam"
    assert fake.calls == [("a.png", 40.0, 30.0)]
    assert client.get(f"/api/images/{iid}/annotations").json() == []


def test_point_box_is_clamped_to_the_image(client, use_pointer):
    _, _, iid = setup_image(client, w=200, h=100)
    use_pointer(FakePointer(box=(150.0, 60.0, 100.0, 80.0)))
    box = client.post(f"/api/images/{iid}/point-box", json={"x": 160, "y": 70}).json()["bbox"]
    assert box["x"] + box["w"] <= 200 and box["y"] + box["h"] <= 100


def test_point_outside_the_image_is_rejected(client, use_pointer):
    _, _, iid = setup_image(client, w=200, h=100)
    use_pointer(FakePointer())
    assert client.post(f"/api/images/{iid}/point-box", json={"x": 500, "y": 5}).status_code == 422
    assert client.post(f"/api/images/{iid}/point-box", json={"x": -3, "y": 5}).status_code == 422


def test_no_object_found_is_a_404(client, use_pointer):
    _, _, iid = setup_image(client)
    use_pointer(FakePointer(error=NoObjectFound()))
    assert client.post(f"/api/images/{iid}/point-box", json={"x": 5, "y": 5}).status_code == 404


def test_model_service_down_is_a_503(client, use_pointer):
    _, _, iid = setup_image(client)
    use_pointer(FakePointer(error=ModelUnavailable("down")))
    r = client.post(f"/api/images/{iid}/point-box", json={"x": 5, "y": 5})
    assert r.status_code == 503
    assert r.json()["detail"] == "down"


def test_unknown_image_is_a_404(client, use_pointer):
    use_pointer(FakePointer())
    assert client.post("/api/images/999/point-box", json={"x": 5, "y": 5}).status_code == 404

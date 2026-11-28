import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.db import Base, get_db, get_session_factory
from app.main import app
from app.storage import Storage, get_storage


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: TestingSession
    app.dependency_overrides[get_storage] = lambda: Storage(tmp_path / "storage")
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


import pytest  # noqa: E402
from PIL import Image  # noqa: E402

from app.model_client import ModelInfo, Prediction, get_model_client  # noqa: E402

GOOD = Prediction("bottle", 0.9, 10, 10, 40, 40)  # matches the ground-truth box below
BAD = Prediction("bottle", 0.2, 60, 60, 20, 20)  # matches nothing


class FakeModel:
    def __init__(self, name="fake-model"):
        self.name = name
        self.calls = 0

    def info(self):
        return ModelInfo(True, self.name, ["bottle"])

    def predict(self, filename, data, threshold, model=None, labels=None):
        self.calls += 1
        return self.name, [GOOD, BAD]


@pytest.fixture
def model():
    fake = FakeModel()
    app.dependency_overrides[get_model_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_model_client, None)


def png(i):
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), (i % 250, (i * 7) % 250, (i * 13) % 250)).save(buf, "PNG")
    return buf.getvalue()


def make_project(client, n_calib=40, n_pool=10):
    pid = client.post("/api/projects", json={"name": "ds"}).json()["id"]
    cid = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()["id"]
    ids = {"calib": [], "pool": []}
    for i in range(n_calib + n_pool):
        kind = "calib" if i < n_calib else "pool"
        r = client.post(
            f"/api/projects/{pid}/images",
            files=[("files", (f"{i}.png", png(i + 1), "image/png"))],
            data={"split": "calib"} if kind == "calib" else {"split": "test"},
        )
        iid = r.json()["uploaded"][0]["id"]
        ids[kind].append(iid)
        if kind == "calib":
            client.post(
                f"/api/images/{iid}/annotations",
                json={"class_id": cid, "bbox": {"x": 10, "y": 10, "w": 40, "h": 40}},
            )
    return pid, cid, ids


def start(client, pid, **body):
    r = client.post(f"/api/projects/{pid}/auto-label", json=body)
    assert r.status_code == 202, r.text
    return client.get(f"/api/jobs/{r.json()['id']}").json()  # background task already ran


def annotations(client, image_ids):
    out = []
    for iid in image_ids:
        out += client.get(f"/api/images/{iid}/annotations").json()
    return out

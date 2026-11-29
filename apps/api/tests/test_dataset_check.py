from test_suggest import setup_image

from app.dataset_check import DUPLICATE_IOU, iou, is_tiny


def _box(client, iid, cid, x, y, w, h):
    r = client.post(
        f"/api/images/{iid}/annotations",
        json={"class_id": cid, "bbox": {"x": x, "y": y, "w": w, "h": h}},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_iou_identical_disjoint_and_half():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 5, 5)) == 0.0
    assert abs(iou((0, 0, 10, 10), (5, 0, 10, 10)) - 1 / 3) < 1e-9


def test_is_tiny_by_side_and_by_area():
    assert is_tiny(5, 50, 1000, 1000)
    assert is_tiny(20, 20, 4000, 4000)
    assert not is_tiny(40, 40, 1000, 1000)


def test_empty_project_reports_empty_images(client):
    pid, cid, iid = setup_image(client)
    c = client.get(f"/api/projects/{pid}/dataset-check").json()
    assert c["boxes"] == 0 and c["empty_images"]["total"] == 1
    assert any("no boxes" in f for f in c["findings"])
    assert any("bottle" in f for f in c["findings"])


def test_counts_tiny_and_duplicates(client):
    pid, cid, iid = setup_image(client, w=200, h=100)
    _box(client, iid, cid, 10, 10, 50, 40)
    _box(client, iid, cid, 11, 10, 50, 40)  # almost the same box
    _box(client, iid, cid, 100, 50, 4, 4)  # tiny
    c = client.get(f"/api/projects/{pid}/dataset-check").json()
    assert c["boxes"] == 3
    assert c["per_class"][0]["boxes"] == 3
    assert c["tiny"]["total"] == 1
    assert c["duplicates"]["total"] == 1
    assert c["duplicates"]["examples"][0]["iou"] >= DUPLICATE_IOU
    assert c["empty_images"]["total"] == 0


def test_unknown_project_is_404(client):
    assert client.get("/api/projects/999/dataset-check").status_code == 404

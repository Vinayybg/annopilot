import io

import pytest
from PIL import Image

from app import geometry


def setup_image(client, name="p", w=200, h=100):
    pid = client.post("/api/projects", json={"name": name}).json()["id"]
    cid = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()["id"]
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (9, 9, 9)).save(buf, "PNG")
    r = client.post(
        f"/api/projects/{pid}/images", files=[("files", ("a.png", buf.getvalue(), "image/png"))]
    )
    return pid, cid, r.json()["uploaded"][0]["id"]


def box(x=10, y=10, w=50, h=30):
    return {"x": x, "y": y, "w": w, "h": h}


def test_create_box_annotation(client):
    _, cid, iid = setup_image(client)
    r = client.post(f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box()})
    assert r.status_code == 201
    a = r.json()
    assert a["bbox"] == box() and a["polygon"] is None
    assert (a["source"], a["status"], a["score"]) == ("manual", "accepted", None)


def test_polygon_derives_bbox(client):
    _, cid, iid = setup_image(client)
    poly = [[[10, 10], [60, 10], [60, 40], [10, 40]]]
    a = client.post(
        f"/api/images/{iid}/annotations", json={"class_id": cid, "polygon": poly}
    ).json()
    assert a["bbox"] == box(10, 10, 50, 30)
    assert a["polygon"] == [[[10, 10], [60, 10], [60, 40], [10, 40]]]


def test_geometry_is_clipped_to_image(client):
    _, cid, iid = setup_image(client, w=200, h=100)
    a = client.post(
        f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box(-20, 80, 100, 100)}
    ).json()
    assert a["bbox"] == box(0, 80, 80, 20)


def test_invalid_geometry_rejected(client):
    _, cid, iid = setup_image(client)
    url = f"/api/images/{iid}/annotations"
    assert client.post(url, json={"class_id": cid}).status_code == 422
    assert client.post(url, json={"class_id": cid, "bbox": box(300, 10, 20, 20)}).status_code == 422
    assert client.post(url, json={"class_id": cid, "bbox": box(10, 10, 0.2, 20)}).status_code == 422
    two_points = [[[1, 1], [20, 20]]]
    assert client.post(url, json={"class_id": cid, "polygon": two_points}).status_code == 422
    line = [[[1, 1], [20, 20], [40, 40]]]  # zero area
    assert client.post(url, json={"class_id": cid, "polygon": line}).status_code == 422


def test_class_must_belong_to_the_image_project(client):
    _, _, iid = setup_image(client, "a")
    _, other_cid, _ = setup_image(client, "b")
    r = client.post(f"/api/images/{iid}/annotations", json={"class_id": other_cid, "bbox": box()})
    assert r.status_code == 422


def test_model_proposal_fields_roundtrip(client):
    _, cid, iid = setup_image(client)
    a = client.post(
        f"/api/images/{iid}/annotations",
        json={
            "class_id": cid,
            "bbox": box(),
            "source": "model",
            "status": "proposed",
            "score": 0.83,
            "model_name": "rfdetr-small",
        },
    ).json()
    assert (a["source"], a["status"], a["score"], a["model_name"]) == (
        "model",
        "proposed",
        0.83,
        "rfdetr-small",
    )
    assert (
        client.post(
            f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box(), "score": 1.5}
        ).status_code
        == 422
    )


def test_bulk_create_is_all_or_nothing(client):
    _, cid, iid = setup_image(client)
    url = f"/api/images/{iid}/annotations/bulk"
    ok = {"class_id": cid, "bbox": box()}
    bad = {"class_id": cid, "bbox": box(500, 500, 10, 10)}
    assert client.post(url, json={"annotations": [ok, bad]}).status_code == 422
    assert client.get(f"/api/images/{iid}/annotations").json() == []
    r = client.post(url, json={"annotations": [ok, ok]})
    assert r.status_code == 201 and len(r.json()) == 2


def test_update_class_status_and_box(client):
    pid, cid, iid = setup_image(client)
    cid2 = client.post(f"/api/projects/{pid}/classes", json={"name": "cap"}).json()["id"]
    a = client.post(
        f"/api/images/{iid}/annotations",
        json={"class_id": cid, "bbox": box(), "source": "model", "status": "proposed"},
    ).json()
    r = client.patch(
        f"/api/annotations/{a['id']}",
        json={"class_id": cid2, "status": "accepted", "bbox": box(20, 20, 40, 40)},
    )
    assert r.status_code == 200
    out = r.json()
    assert (out["class_id"], out["status"], out["bbox"]) == (cid2, "accepted", box(20, 20, 40, 40))
    assert out["source"] == "model"  # provenance is kept when a human edits it


def test_editing_box_of_polygon_is_rejected_but_polygon_edit_works(client):
    _, cid, iid = setup_image(client)
    poly = [[[10, 10], [60, 10], [60, 40]]]
    a = client.post(
        f"/api/images/{iid}/annotations", json={"class_id": cid, "polygon": poly}
    ).json()
    assert client.patch(f"/api/annotations/{a['id']}", json={"bbox": box()}).status_code == 422
    new_poly = [[[20, 20], [80, 20], [80, 70]]]
    r = client.patch(f"/api/annotations/{a['id']}", json={"polygon": new_poly})
    assert r.json()["bbox"] == box(20, 20, 60, 50)


def test_delete_and_missing(client):
    _, cid, iid = setup_image(client)
    a = client.post(f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box()}).json()
    assert client.delete(f"/api/annotations/{a['id']}").status_code == 204
    assert client.get(f"/api/annotations/{a['id']}").status_code == 404
    assert client.get("/api/images/999/annotations").status_code == 404


def test_events_log_create_update_delete(client):
    pid, cid, iid = setup_image(client)
    a = client.post(f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box()}).json()
    client.patch(f"/api/annotations/{a['id']}", json={"status": "rejected"})
    client.delete(f"/api/annotations/{a['id']}")
    ev = client.get(f"/api/projects/{pid}/events").json()
    assert [e["action"] for e in ev] == ["delete", "update", "create"]  # newest first
    assert ev[1]["data"]["before"]["status"] == "accepted"
    assert ev[1]["data"]["after"]["status"] == "rejected"
    assert all(e["annotation_id"] == a["id"] for e in ev)


def test_class_in_use_cannot_be_deleted(client):
    pid, cid, iid = setup_image(client)
    a = client.post(f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box()}).json()
    assert client.delete(f"/api/projects/{pid}/classes/{cid}").status_code == 409
    client.delete(f"/api/annotations/{a['id']}")
    assert client.delete(f"/api/projects/{pid}/classes/{cid}").status_code == 204


def test_deleting_image_and_project_remove_annotations(client):
    pid, cid, iid = setup_image(client)
    a = client.post(f"/api/images/{iid}/annotations", json={"class_id": cid, "bbox": box()}).json()
    assert client.delete(f"/api/images/{iid}").status_code == 204
    assert client.get(f"/api/annotations/{a['id']}").status_code == 404
    assert client.delete(f"/api/projects/{pid}").status_code == 204


@pytest.mark.parametrize(
    ("ring", "area"),
    [([(0, 0), (10, 0), (10, 10), (0, 10)], 100.0), ([(0, 0), (4, 0), (0, 3)], 6.0)],
)
def test_polygon_area(ring, area):
    assert geometry.polygon_area([ring]) == area


def test_polygon_area_subtracts_holes():
    outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
    hole = [(2, 2), (4, 2), (4, 4), (2, 4)]
    assert geometry.polygon_area([outer, hole]) == 96.0

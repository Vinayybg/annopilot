import io
import json
import zipfile

from PIL import Image


def make(client):
    pid = client.post("/api/projects", json={"name": "My Set"}).json()["id"]
    bottle = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()["id"]
    can = client.post(f"/api/projects/{pid}/classes", json={"name": "can"}).json()["id"]
    ids = []
    for i, split in enumerate(["train", "test"]):
        buf = io.BytesIO()
        Image.new("RGB", (200, 100), (i, i, i)).save(buf, "PNG")
        r = client.post(
            f"/api/projects/{pid}/images",
            files=[("files", ("a.png", buf.getvalue(), "image/png"))],
            data={"split": split},
        )
        ids.append(r.json()["uploaded"][0]["id"])
    return pid, bottle, can, ids


def post(client, image_id, cls, **kw):
    body = {"class_id": cls, "bbox": {"x": 10, "y": 10, "w": 40, "h": 20}} | kw
    return client.post(f"/api/images/{image_id}/annotations", json=body).json()


def test_export_contains_only_reviewed_annotations_and_valid_coco(client):
    pid, bottle, can, (i1, i2) = make(client)
    post(client, i1, bottle)  # manual, accepted
    post(
        client,
        i1,
        can,
        polygon=[[[10, 10], [50, 10], [50, 30], [10, 30]]],
        bbox=None,
    )
    post(client, i1, bottle, source="model", status="proposed", score=0.4, model_name="m")
    post(client, i1, bottle, source="model", status="rejected", score=0.3, model_name="m")
    post(client, i2, can, source="model", status="auto_accepted", score=0.95, model_name="m")
    post(client, i2, can, source="model", status="accepted", score=0.8, model_name="m")

    r = client.get(f"/api/projects/{pid}/export/coco")
    assert r.status_code == 200
    assert "My_Set_coco.zip" in r.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert {"annotations.json", "certificate.json", "README.txt"} <= set(names)
    coco = json.loads(zf.read("annotations.json"))
    assert [c["name"] for c in coco["categories"]] == ["bottle", "can"]
    assert len(coco["images"]) == 2 and len(coco["annotations"]) == 4  # no proposed/rejected
    for img in coco["images"]:
        assert img["file_name"] in names
    poly = next(a for a in coco["annotations"] if a["segmentation"])
    assert poly["segmentation"] == [[10, 10, 50, 10, 50, 30, 10, 30]]
    assert poly["area"] == 800 and poly["category_id"] == 2
    box = next(a for a in coco["annotations"] if not a["segmentation"] and a["image_id"] == i1)
    assert box["bbox"] == [10, 10, 40, 20] and box["area"] == 800

    cert = json.loads(zf.read("certificate.json"))
    assert cert["provenance"] == {
        "drawn_by_human": 2,
        "model_suggestion_reviewed_by_human": 1,
        "model_auto_accepted_without_review": 1,
    }
    assert cert["human_verified_share"] == 0.75
    assert cert["per_class"] == {"bottle": 1, "can": 3}
    assert cert["error_control"]["audited"] == 0 and cert["error_control"]["target_error"] is None


def test_export_can_be_limited_to_a_split(client):
    pid, bottle, can, (i1, i2) = make(client)
    post(client, i1, bottle)
    post(client, i2, can)
    r = client.get(f"/api/projects/{pid}/export/coco?split=test")
    coco = json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("annotations.json"))
    assert [i["id"] for i in coco["images"]] == [i2]
    assert len(coco["annotations"]) == 1


def test_export_without_accepted_annotations_is_409(client):
    pid, bottle, _, (i1, _) = make(client)
    post(client, i1, bottle, source="model", status="proposed", score=0.5, model_name="m")
    assert client.get(f"/api/projects/{pid}/export/coco").status_code == 409


def test_export_unknown_project_404(client):
    assert client.get("/api/projects/999/export/coco").status_code == 404


def test_preview_returns_certificate_without_zip(client):
    pid, bottle, _, (i1, _) = make(client)
    post(client, i1, bottle)
    cert = client.get(f"/api/projects/{pid}/export/preview").json()
    assert cert["annotations"] == 1 and cert["human_verified_share"] == 1.0


def test_compact_export_scales_boxes_and_images(client):
    pid, bottle, _, (i1, _) = make(client)  # images are 200x100
    post(client, i1, bottle)  # box 10,10,40,20
    r = client.get(f"/api/projects/{pid}/export/coco?max_side=256")  # no enlargement: 200 < 256
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    coco = json.loads(zf.read("annotations.json"))
    assert (coco["images"][0]["width"], coco["images"][0]["height"]) == (200, 100)

    r = client.get(f"/api/projects/{pid}/export/coco?max_side=256")
    # use a bigger image to force a shrink
    buf = io.BytesIO()
    Image.new("RGB", (1000, 500), (7, 7, 7)).save(buf, "PNG")
    big = client.post(
        f"/api/projects/{pid}/images",
        files=[("files", ("big.png", buf.getvalue(), "image/png"))],
    ).json()["uploaded"][0]["id"]
    post(client, big, bottle, bbox={"x": 100, "y": 100, "w": 400, "h": 200})
    r = client.get(f"/api/projects/{pid}/export/coco?max_side=500")
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    coco = json.loads(zf.read("annotations.json"))
    img = next(i for i in coco["images"] if i["id"] == big)
    assert (img["width"], img["height"]) == (500, 250)
    ann = next(a for a in coco["annotations"] if a["image_id"] == big)
    assert ann["bbox"] == [50, 50, 200, 100] and ann["area"] == 20000
    with Image.open(io.BytesIO(zf.read(img["file_name"]))) as im:
        assert im.size == (500, 250)
    assert img["file_name"].endswith(".jpg")


def test_compact_export_scales_polygons(client):
    pid, bottle, _, _ = make(client)
    buf = io.BytesIO()
    Image.new("RGB", (1000, 500), (7, 7, 7)).save(buf, "PNG")
    big = client.post(
        f"/api/projects/{pid}/images",
        files=[("files", ("big.png", buf.getvalue(), "image/png"))],
    ).json()["uploaded"][0]["id"]
    post(client, big, bottle, bbox=None, polygon=[[[100, 100], [500, 100], [500, 300], [100, 300]]])
    r = client.get(f"/api/projects/{pid}/export/coco?max_side=500")
    coco = json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("annotations.json"))
    ann = next(a for a in coco["annotations"] if a["image_id"] == big)
    assert ann["segmentation"] == [[50, 50, 250, 50, 250, 150, 50, 150]]
    assert ann["bbox"] == [50, 50, 200, 100] and ann["area"] == 20000


def test_annotations_only_export_has_no_images(client):
    pid, bottle, _, (i1, _) = make(client)
    post(client, i1, bottle)
    r = client.get(f"/api/projects/{pid}/export/coco?include_images=false")
    names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert not any(n.startswith("images/") for n in names)


def test_yolo_export_has_normalised_labels_and_class_file(client):
    pid, bottle, can, (i1, i2) = make(client)
    post(client, i1, bottle)  # box x10 y10 w40 h20 on a 200x100 image
    post(client, i2, can)
    r = client.get(f"/api/projects/{pid}/export/yolo")
    assert r.status_code == 200 and "My_Set_yolo.zip" in r.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    assert {"data.yaml", "certificate.json", "README.txt"} <= set(names)
    labels = {n: zf.read(n).decode() for n in names if n.startswith("labels/")}
    assert len(labels) == 2
    lines = [line for text in labels.values() for line in text.splitlines()]
    by_class = {line.split()[0]: line.split() for line in lines}
    # bottle is class 0: centre (30, 20) of 200x100, size 40x20
    assert by_class["0"][1:] == ["0.150000", "0.200000", "0.200000", "0.200000"]
    assert "1" in by_class
    yaml = zf.read("data.yaml").decode()
    assert "0: bottle" in yaml and "1: can" in yaml
    assert not any(n.endswith("annotations.json") for n in names)


def test_voc_export_has_one_xml_per_image_with_pixel_boxes(client):
    import xml.etree.ElementTree as ET

    pid, bottle, can, (i1, i2) = make(client)
    post(client, i1, bottle)
    r = client.get(f"/api/projects/{pid}/export/voc?include_images=false")
    assert r.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    xmls = [n for n in zf.namelist() if n.startswith("Annotations/")]
    assert len(xmls) == 2  # an image without boxes still gets an (empty) file
    with_box = next(
        root for n in xmls if (root := ET.fromstring(zf.read(n))).find("object") is not None
    )
    assert with_box.find("size/width").text == "200"
    box = with_box.find("object/bndbox")
    assert [box.find(t).text for t in ("xmin", "ymin", "xmax", "ymax")] == ["11", "11", "50", "30"]
    assert with_box.find("object/name").text == "bottle"


def test_other_formats_refuse_an_empty_export(client):
    pid, *_ = make(client)
    assert client.get(f"/api/projects/{pid}/export/yolo").status_code == 409
    assert client.get(f"/api/projects/{pid}/export/voc").status_code == 409

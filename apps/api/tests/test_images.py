import io

from PIL import Image

from app.routers import images as images_router


def png_bytes(w=40, h=20, color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def rotated_jpeg_bytes(w=60, h=30):
    """A landscape JPEG that carries EXIF orientation 6 (displayed as portrait)."""
    im = Image.new("RGB", (w, h), (10, 120, 200))
    exif = Image.Exif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def new_project(client, name="p"):
    return client.post("/api/projects", json={"name": name}).json()["id"]


def upload(client, pid, *files):
    payload = [("files", (name, data, "application/octet-stream")) for name, data in files]
    return client.post(f"/api/projects/{pid}/images", files=payload)


def test_upload_returns_metadata(client):
    pid = new_project(client)
    r = upload(client, pid, ("a.png", png_bytes(40, 20)))
    assert r.status_code == 201
    img = r.json()["uploaded"][0]
    assert (img["width"], img["height"], img["filename"]) == (40, 20, "a.png")
    assert img["split"] is None and len(img["sha256"]) == 64


def test_exif_rotation_swaps_reported_size(client):
    pid = new_project(client)
    img = upload(client, pid, ("r.jpg", rotated_jpeg_bytes(60, 30))).json()["uploaded"][0]
    assert (img["width"], img["height"]) == (30, 60)


def test_duplicate_and_invalid_files_are_skipped(client):
    pid = new_project(client)
    data = png_bytes()
    first = upload(client, pid, ("a.png", data), ("notes.txt", b"hello")).json()
    assert len(first["uploaded"]) == 1
    assert first["skipped"][0]["filename"] == "notes.txt"
    second = upload(client, pid, ("again.png", data)).json()
    assert second["uploaded"] == [] and "Duplicate" in second["skipped"][0]["reason"]


def test_same_image_allowed_in_two_projects(client):
    p1, p2 = new_project(client, "a"), new_project(client, "b")
    data = png_bytes()
    assert len(upload(client, p1, ("a.png", data)).json()["uploaded"]) == 1
    assert len(upload(client, p2, ("a.png", data)).json()["uploaded"]) == 1


def test_oversized_file_is_skipped(client, monkeypatch):
    monkeypatch.setattr(images_router, "MAX_UPLOAD_BYTES", 100)
    pid = new_project(client)
    r = upload(client, pid, ("big.png", png_bytes(200, 200))).json()
    assert r["uploaded"] == [] and "50 MB" in r["skipped"][0]["reason"]


def test_list_pagination_and_total(client):
    pid = new_project(client)
    for i in range(5):
        upload(client, pid, (f"{i}.png", png_bytes(10 + i, 10)))
    page = client.get(f"/api/projects/{pid}/images?limit=2&offset=1").json()
    assert page["total"] == 5 and len(page["items"]) == 2
    assert [i["filename"] for i in page["items"]] == ["1.png", "2.png"]


def test_file_and_thumbnail_download(client):
    pid = new_project(client)
    data = png_bytes(400, 200)
    iid = upload(client, pid, ("a.png", data)).json()["uploaded"][0]["id"]
    f = client.get(f"/api/images/{iid}/file")
    assert f.status_code == 200 and f.content == data and f.headers["content-type"] == "image/png"
    t = client.get(f"/api/images/{iid}/thumbnail")
    thumb = Image.open(io.BytesIO(t.content))
    assert t.headers["content-type"] == "image/jpeg" and max(thumb.size) == 320


def test_delete_image_removes_files(client, tmp_path):
    pid = new_project(client)
    iid = upload(client, pid, ("a.png", png_bytes())).json()["uploaded"][0]["id"]
    assert any((tmp_path / "storage").rglob("*.png"))
    assert client.delete(f"/api/images/{iid}").status_code == 204
    assert not any((tmp_path / "storage").rglob("*.png"))
    assert client.get(f"/api/images/{iid}").status_code == 404


def test_delete_project_removes_its_files(client, tmp_path):
    pid = new_project(client)
    upload(client, pid, ("a.png", png_bytes()))
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert not (tmp_path / "storage" / "projects" / str(pid)).exists()


def test_upload_to_missing_project_is_404(client):
    assert upload(client, 999, ("a.png", png_bytes())).status_code == 404


def test_truncated_image_is_skipped(client):
    pid = new_project(client)
    r = upload(client, pid, ("cut.png", png_bytes(200, 200)[:60])).json()
    assert r["uploaded"] == [] and "not a valid image" in r["skipped"][0]["reason"]


def test_upload_can_assign_a_split(client):
    import io

    from PIL import Image as PILImage

    pid = client.post("/api/projects", json={"name": "s"}).json()["id"]
    buf = io.BytesIO()
    PILImage.new("RGB", (20, 20), (1, 2, 3)).save(buf, "PNG")
    r = client.post(
        f"/api/projects/{pid}/images",
        files=[("files", ("a.png", buf.getvalue(), "image/png"))],
        data={"split": "calib"},
    )
    assert r.json()["uploaded"][0]["split"] == "calib"
    listed = client.get(f"/api/projects/{pid}/images?split=calib").json()
    assert listed["total"] == 1
    bad = client.post(
        f"/api/projects/{pid}/images",
        files=[("files", ("b.png", b"x", "image/png"))],
        data={"split": "nonsense"},
    )
    assert bad.status_code == 422

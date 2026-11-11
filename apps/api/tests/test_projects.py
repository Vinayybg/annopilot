def make_project(client, name="Litter"):
    r = client.post("/api/projects", json={"name": name, "description": "TACO"})
    assert r.status_code == 201
    return r.json()


def test_create_and_get_project(client):
    p = make_project(client)
    assert p["name"] == "Litter" and p["classes"] == []
    assert client.get(f"/api/projects/{p['id']}").json()["description"] == "TACO"
    assert len(client.get("/api/projects").json()) == 1


def test_project_name_is_trimmed_and_unique(client):
    make_project(client, "  Litter  ")
    r = client.post("/api/projects", json={"name": "Litter"})
    assert r.status_code == 409


def test_empty_project_name_rejected(client):
    assert client.post("/api/projects", json={"name": "   "}).status_code == 422


def test_update_project(client):
    p = make_project(client)
    r = client.patch(f"/api/projects/{p['id']}", json={"description": "new"})
    assert r.status_code == 200 and r.json()["description"] == "new"


def test_missing_project_is_404(client):
    assert client.get("/api/projects/999").status_code == 404
    assert client.delete("/api/projects/999").status_code == 404


def test_classes_crud_and_order(client):
    pid = make_project(client)["id"]
    a = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()
    b = client.post(
        f"/api/projects/{pid}/classes", json={"name": "cigarette", "color": "#00ff00"}
    ).json()
    assert (a["position"], b["position"]) == (0, 1)
    names = [c["name"] for c in client.get(f"/api/projects/{pid}/classes").json()]
    assert names == ["bottle", "cigarette"]

    r = client.patch(f"/api/projects/{pid}/classes/{a['id']}", json={"name": "glass bottle"})
    assert r.json()["name"] == "glass bottle"
    assert client.delete(f"/api/projects/{pid}/classes/{b['id']}").status_code == 204
    assert len(client.get(f"/api/projects/{pid}/classes").json()) == 1


def test_duplicate_class_name_conflict(client):
    pid = make_project(client)["id"]
    client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"})
    r = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"})
    assert r.status_code == 409


def test_same_class_name_in_two_projects_is_fine(client):
    p1, p2 = make_project(client, "A")["id"], make_project(client, "B")["id"]
    assert client.post(f"/api/projects/{p1}/classes", json={"name": "x"}).status_code == 201
    assert client.post(f"/api/projects/{p2}/classes", json={"name": "x"}).status_code == 201


def test_invalid_color_rejected(client):
    pid = make_project(client)["id"]
    r = client.post(f"/api/projects/{pid}/classes", json={"name": "x", "color": "red"})
    assert r.status_code == 422


def test_class_of_other_project_is_404(client):
    p1, p2 = make_project(client, "A")["id"], make_project(client, "B")["id"]
    cid = client.post(f"/api/projects/{p1}/classes", json={"name": "x"}).json()["id"]
    assert client.patch(f"/api/projects/{p2}/classes/{cid}", json={"name": "y"}).status_code == 404


def test_deleting_project_removes_its_classes(client):
    pid = make_project(client)["id"]
    client.post(f"/api/projects/{pid}/classes", json={"name": "x"})
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert client.get(f"/api/projects/{pid}/classes").status_code == 404

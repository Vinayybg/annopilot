from conftest import make_project, start


def test_effort_counts_and_saving(client, model):
    pid, cid, ids = make_project(client)  # 40 human-drawn boxes on the calibration images
    e = client.get(f"/api/projects/{pid}/effort").json()
    assert e["boxes"] == 0 and e["saved_share"] is None  # reference labels are not "assisted"
    start(client, pid, alpha=0.1)  # 10 auto-accepted boxes on the pool images
    e = client.get(f"/api/projects/{pid}/effort").json()
    assert e["counts"] == {
        "drawn": 0,
        "confirmed": 0,
        "corrected": 0,
        "rejected": 0,
        "auto": 10,
    }
    assert e["saved_share"] == 1.0  # assumed times: drawn 8 s, auto 0 s
    assert e["seconds_per_box"]["drawn"]["basis"] == "assumed"


def test_confirmed_and_corrected_are_told_apart(client, model):
    pid, cid, ids = make_project(client)
    start(client, pid, alpha=0.1, review_threshold=0.1)
    proposed = [
        a
        for i in ids["pool"]
        for a in client.get(f"/api/images/{i}/annotations").json()
        if a["status"] == "proposed"
    ]
    client.patch(f"/api/annotations/{proposed[0]['id']}", json={"status": "accepted"})
    client.patch(
        f"/api/annotations/{proposed[1]['id']}",
        json={"status": "accepted", "bbox": {"x": 62, "y": 62, "w": 20, "h": 20}},
    )
    c = client.get(f"/api/projects/{pid}/effort").json()["counts"]
    assert (c["confirmed"], c["corrected"]) == (1, 1)


def test_rejected_suggestions_cost_time_but_are_not_boxes(client, model):
    pid, cid, ids = make_project(client)
    start(client, pid, alpha=0.1, review_threshold=0.1)
    proposed = [
        a
        for i in ids["pool"]
        for a in client.get(f"/api/images/{i}/annotations").json()
        if a["status"] == "proposed"
    ]
    before = client.get(f"/api/projects/{pid}/effort").json()
    client.patch(f"/api/annotations/{proposed[0]['id']}", json={"status": "rejected"})
    after = client.get(f"/api/projects/{pid}/effort").json()
    assert after["counts"]["rejected"] == 1
    assert after["boxes"] == before["boxes"]
    assert after["assisted_seconds"] == before["assisted_seconds"] + 1.0  # assumed 1 s

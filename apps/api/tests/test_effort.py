from conftest import make_project, start


def test_effort_counts_and_saving(client, model):
    pid, cid, ids = make_project(client)  # 40 human-drawn boxes on the calibration images
    e = client.get(f"/api/projects/{pid}/effort").json()
    assert e["counts"] == {"drawn": 40, "confirmed": 0, "corrected": 0, "auto": 0}
    assert e["saved_share"] == 0.0
    start(client, pid, alpha=0.1)  # 10 auto-accepted boxes
    e = client.get(f"/api/projects/{pid}/effort").json()
    assert e["counts"]["auto"] == 10 and e["boxes"] == 50
    assert e["saved_share"] == round(1 - 40 / 50, 4)  # assumed times: drawn 8 s, auto 0 s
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

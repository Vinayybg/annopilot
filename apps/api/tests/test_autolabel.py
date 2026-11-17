from conftest import annotations, make_project, start


def test_confident_boxes_are_auto_accepted_and_weak_ones_left_alone(client, model):
    pid, _, ids = make_project(client)
    job = start(client, pid, alpha=0.1)
    assert job["status"] == "done", job["message"]
    anns = annotations(client, ids["pool"])
    assert [a["status"] for a in anns] == ["auto_accepted"] * 10  # BAD (0.2) is below 0.3
    assert all(a["source"] == "model" and a["score"] == 0.9 for a in anns)
    res = job["result"]
    assert res["auto_accepted"] == 10 and res["proposed_for_review"] == 0
    assert res["calibration"]["images"] == 40 and res["pool"]["images"] == 10
    assert res["calibration"]["predictions"] == 80
    # calibration images keep exactly their human boxes
    assert len(annotations(client, ids["calib"])) == 40


def test_medium_confidence_goes_to_review(client, model):
    pid, _, ids = make_project(client)
    job = start(client, pid, alpha=0.1, review_threshold=0.1)
    assert job["result"]["auto_accepted"] == 10 and job["result"]["proposed_for_review"] == 10
    statuses = sorted(a["status"] for a in annotations(client, ids["pool"]))
    assert statuses == ["auto_accepted"] * 10 + ["proposed"] * 10


def test_rerun_replaces_unreviewed_results_and_keeps_confirmed_images(client, model):
    pid, _, ids = make_project(client)
    start(client, pid, alpha=0.1)
    first = ids["pool"][0]
    [ann] = client.get(f"/api/images/{first}/annotations").json()
    client.patch(f"/api/annotations/{ann['id']}", json={"status": "accepted"})  # human confirms
    job = start(client, pid, alpha=0.1)
    assert job["result"]["pool"]["images"] == 9  # the confirmed image is no longer in the pool
    all_pool = annotations(client, ids["pool"])
    assert len(all_pool) == 10  # no duplicates piled up
    assert sorted(a["status"] for a in all_pool) == ["accepted"] + ["auto_accepted"] * 9


def test_second_run_reuses_cached_predictions(client, model):
    pid, _, _ = make_project(client)
    start(client, pid)
    calls = model.calls
    assert calls == 50
    start(client, pid, alpha=0.2)
    assert model.calls == calls


def test_fails_clearly_without_enough_calibration_images(client, model):
    pid, _, _ = make_project(client, n_calib=5, n_pool=3)
    job = start(client, pid)
    assert job["status"] == "failed" and "calibration" in job["message"]


def test_fails_without_unlabeled_images(client, model):
    pid, _, _ = make_project(client, n_calib=40, n_pool=0)
    job = start(client, pid)
    assert job["status"] == "failed" and "unlabeled" in job["message"]


def test_latest_and_validation(client, model):
    pid, _, _ = make_project(client)
    assert client.get(f"/api/projects/{pid}/auto-label/latest").status_code == 404
    start(client, pid, alpha=0.15)
    latest = client.get(f"/api/projects/{pid}/auto-label/latest").json()
    assert latest["params"]["alpha"] == 0.15 and latest["status"] == "done"
    assert client.post(f"/api/projects/{pid}/auto-label", json={"alpha": 0.9}).status_code == 422
    assert client.post("/api/projects/999/auto-label", json={}).status_code == 404

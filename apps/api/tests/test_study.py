from datetime import UTC, datetime, timedelta

import pytest
from conftest import png

from app import study
from app.conformal import Item
from app.db import get_db
from app.main import app
from app.model_client import get_model_client
from app.storage import get_storage


def test_plan_is_counterbalanced():
    rows = study.plan(4)
    steps = [s for p in rows for s in p["steps"]]
    assert len(steps) == 8
    for batch in ("A", "B"):
        conds = [s["condition"] for s in steps if s["batch"] == batch]
        assert sorted(conds) == ["assisted", "assisted", "manual", "manual"]
    assert sorted(s["condition"] for s in steps if s["position"] == 1) == [
        "assisted",
        "assisted",
        "manual",
        "manual",
    ]
    for p in rows:  # each person labels each batch once, in both conditions
        assert sorted(s["batch"] for s in p["steps"]) == ["A", "B"]
        assert sorted(s["condition"] for s in p["steps"]) == ["assisted", "manual"]
    assert [p["participant"] for p in study.plan(5)][-1] == "P5"


def test_pick_batches_are_disjoint_balanced_and_repeatable():
    candidates = [(i, 1 + i % 6) for i in range(100)]
    b = study.pick_batches(candidates, size=10, seed=3)
    assert len(b["A"]) == len(b["B"]) == 10 and len(b["practice"]) == 3
    ids = b["A"] + b["B"] + b["practice"]
    assert len(set(ids)) == 23
    counts = dict(candidates)
    diff = abs(sum(counts[i] for i in b["A"]) - sum(counts[i] for i in b["B"]))
    assert diff <= 5  # similar number of objects in both batches
    assert study.pick_batches(candidates, size=10, seed=3) == b
    assert study.pick_batches(candidates, size=10, seed=4) != b


def test_pick_batches_needs_enough_images():
    with pytest.raises(ValueError):
        study.pick_batches([(1, 1), (2, 1)], size=5, seed=1)


def test_time_stats_leaves_out_breaks():
    t0 = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
    stamps = [
        t0,
        t0 + timedelta(seconds=5),
        t0 + timedelta(seconds=15),
        t0 + timedelta(seconds=400),
    ]
    s = study.time_stats(stamps)
    assert s["active_seconds"] == 15.0 and s["breaks_excluded"] == 1
    assert s["span_seconds"] == 400.0
    assert study.time_stats([])["active_seconds"] == 0.0
    naive = [datetime(2026, 11, 24, 10, 0, 0), datetime(2026, 11, 24, 10, 0, 7)]
    assert study.time_stats(naive)["active_seconds"] == 7.0


def test_score_boxes_needs_class_overlap_and_one_match_per_reference():
    ref = [Item("bottle", 10, 10, 40, 40), Item("can_metal", 100, 100, 30, 30)]
    final = [
        Item("bottle", 12, 12, 40, 40),  # right
        Item("bottle", 11, 11, 40, 40),  # duplicate of an already matched reference
        Item("cap_lid", 100, 100, 30, 30),  # right place, wrong class
    ]
    s = study.score_boxes(final, ref)
    assert (s["tp"], s["fp"], s["fn"]) == (1, 2, 1)
    assert 0.5 < s["mean_iou"] <= 1.0
    assert study.score_boxes([], ref)["fn"] == 2


def _row(person, cond, images, seconds, tp=5, fp=0, fn=0):
    return {
        "participant": person,
        "condition": cond,
        "images": images,
        "active_seconds": seconds,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def test_aggregate_computes_saved_share_and_paired_differences():
    rows = [
        _row("P1", "manual", 10, 400),
        _row("P1", "assisted", 10, 200),
        _row("P2", "manual", 10, 300),
        _row("P2", "assisted", 10, 330),
    ]
    s = study.aggregate(rows)
    assert s["conditions"]["manual"]["seconds_per_image"] == 35.0
    assert s["conditions"]["assisted"]["seconds_per_image"] == 26.5
    assert s["time_saved_share"] == round(1 - 26.5 / 35.0, 4)
    assert s["participants_faster_assisted"] == 1 and len(s["per_participant"]) == 2
    assert s["conditions"]["manual"]["f1"] == 1.0


def test_aggregate_without_data():
    s = study.aggregate([])
    assert s["time_saved_share"] is None and s["per_participant"] == []


def _source_project(client, n=16):
    pid = client.post("/api/projects", json={"name": "ref"}).json()["id"]
    cid = client.post(f"/api/projects/{pid}/classes", json={"name": "bottle"}).json()["id"]
    for i in range(n):
        r = client.post(
            f"/api/projects/{pid}/images",
            files=[("files", (f"{i}.png", png(i + 1), "image/png"))],
            data={"split": "test"},
        )
        iid = r.json()["uploaded"][0]["id"]
        client.post(
            f"/api/images/{iid}/annotations",
            json={"class_id": cid, "bbox": {"x": 10, "y": 10, "w": 40, "h": 40}},
        )
    return pid, cid


def test_setup_then_analyze_end_to_end(client, model):
    pid, _ = _source_project(client)
    db = next(app.dependency_overrides[get_db]())
    storage = app.dependency_overrides[get_storage]()
    info = study.setup(db, storage, app.dependency_overrides[get_model_client](), pid, 4, 5, 1)
    assert len(info["plan"]) == 4 and info["unmapped"] == 0

    names = {p["name"]: p["id"] for p in client.get("/api/projects").json()}
    assert {"study-practice", "study-P1-first", "study-P4-second"} <= set(names)

    # Plan row P1: first = batch A manual, second = batch B assisted.
    manual_id, assisted_id = names["study-P1-first"], names["study-P1-second"]
    cid = client.get(f"/api/projects/{manual_id}/classes").json()[0]["id"]
    for img in client.get(f"/api/projects/{manual_id}/images").json()["items"]:
        assert client.get(f"/api/images/{img['id']}/annotations").json() == []
        client.post(
            f"/api/images/{img['id']}/annotations",
            json={"class_id": cid, "bbox": {"x": 10, "y": 10, "w": 40, "h": 40}},
        )
    for img in client.get(f"/api/projects/{assisted_id}/images").json()["items"]:
        for a in client.get(f"/api/images/{img['id']}/annotations").json():
            ok = a["score"] > 0.5
            client.patch(
                f"/api/annotations/{a['id']}", json={"status": "accepted" if ok else "rejected"}
            )

    result = study.analyze(db)
    rows = {r["project"]: r for r in result["rows"]}
    assert set(rows) == {"study-P1-first", "study-P1-second"}  # untouched projects are skipped
    manual, assisted = rows["study-P1-first"], rows["study-P1-second"]
    assert manual["condition"] == "manual" and assisted["condition"] == "assisted"
    assert manual["events"] == 5  # five drawn boxes
    assert assisted["events"] == 10  # setup suggestions are not counted, only the review
    for r in (manual, assisted):
        assert (r["tp"], r["fp"], r["fn"]) == (5, 0, 0)
        assert r["f1"] == 1.0 and r["images"] == 5
    assert manual["model_boxes_in_manual_project"] == 0
    assert assisted["images_with_unreviewed_suggestions"] == 0
    md = study.to_markdown(result)
    assert "Time saved with assistance" in md and "| P1 | 1 | A | manual |" in md


def test_setup_refuses_to_run_twice(client, model):
    pid, _ = _source_project(client)
    db = next(app.dependency_overrides[get_db]())
    storage = app.dependency_overrides[get_storage]()
    fake = app.dependency_overrides[get_model_client]()
    study.setup(db, storage, fake, pid, 1, 5, 1)
    with pytest.raises(SystemExit):
        study.setup(db, storage, fake, pid, 1, 5, 1)

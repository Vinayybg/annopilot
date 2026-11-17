from conftest import make_project, start

from app.audit import wilson


def test_wilson_interval_basics():
    assert wilson(0, 0) is None
    lo, hi = wilson(2, 20)
    assert 0 <= lo < 0.1 < hi < 0.4


def test_review_queue_lists_images_with_proposals(client, model):
    pid, _, ids = make_project(client)
    assert client.get(f"/api/projects/{pid}/review-queue").json() == []
    start(client, pid, alpha=0.1, review_threshold=0.1)
    q = client.get(f"/api/projects/{pid}/review-queue").json()
    assert sorted(i["image_id"] for i in q) == sorted(ids["pool"])
    assert all(i["proposed"] == 1 for i in q)


def test_audit_flow_and_certificate(client, model):
    pid, _, _ = make_project(client)
    start(client, pid, alpha=0.1)
    sample = client.post(f"/api/projects/{pid}/audit/sample?k=4").json()
    assert len(sample) == 4 and all(a["status"] == "auto_accepted" for a in sample)
    for a in sample[:3]:
        assert (
            client.post(
                f"/api/annotations/{a['id']}/audit", json={"verdict": "correct"}
            ).status_code
            == 200
        )
    r = client.post(f"/api/annotations/{sample[3]['id']}/audit", json={"verdict": "incorrect"})
    assert r.json()["status"] == "rejected"
    s = client.get(f"/api/projects/{pid}/audit").json()
    assert (s["audited"], s["incorrect"], s["target_error"]) == (4, 1, 0.1)
    assert s["observed_error"] == 0.25 and s["ci95"][0] < 0.25 < s["ci95"][1]
    # audited annotations are not sampled again
    again = client.post(f"/api/projects/{pid}/audit/sample?k=50").json()
    assert not {a["id"] for a in again} & {a["id"] for a in sample}
    cert = client.get(f"/api/projects/{pid}/export/preview").json()
    assert cert["error_control"]["audited"] == 4


def test_audit_rejects_non_auto_annotations(client, model):
    pid, _, ids = make_project(client)
    [ann] = client.get(f"/api/images/{ids['calib'][0]}/annotations").json()
    r = client.post(f"/api/annotations/{ann['id']}/audit", json={"verdict": "correct"})
    assert r.status_code == 409

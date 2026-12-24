# Author: Mashhood Ali
from fastapi.testclient import TestClient
from app import app
client = TestClient(app)
BODY = {"kind": "resize-image", "payload": {"w": 800}, "priority": 3}
def test_create_and_fetch():
    r = client.post("/jobs", json=BODY, headers={"Idempotency-Key": "key-create-1"})
    assert r.status_code == 201 and r.json()["status"] == "queued"
    assert client.get(f"/jobs/{r.json()['id']}").status_code == 200
def test_retry_same_key_returns_same_job():
    a = client.post("/jobs", json=BODY, headers={"Idempotency-Key": "key-retry-22"})
    b = client.post("/jobs", json=BODY, headers={"Idempotency-Key": "key-retry-22"})
    assert a.json()["id"] == b.json()["id"]
def test_same_key_different_payload_conflicts():
    client.post("/jobs", json=BODY, headers={"Idempotency-Key": "key-conflict"})
    r = client.post("/jobs", json={**BODY, "priority": 9},
                    headers={"Idempotency-Key": "key-conflict"})
    assert r.status_code == 409
def test_validation_rejects_bad_input():
    assert client.post("/jobs", json={"kind": "BAD KIND", "payload": {}},
                       headers={"Idempotency-Key": "key-valid-1"}).status_code == 422
    assert client.post("/jobs", json={**BODY, "surprise": 1},
                       headers={"Idempotency-Key": "key-valid-2"}).status_code == 422
    assert client.post("/jobs", json=BODY).status_code == 422  # key required
def test_missing_job_404():
    assert client.get("/jobs/nope").status_code == 404

import unittest

from fastapi.testclient import TestClient

from app import IdempotencyStore, create_app, fingerprint

BODY = {"title": "Replace pump seal", "asset_id": "PMP-1042", "priority": "high"}
HDR = {"Idempotency-Key": "tablet-7-intent-0001", "X-Client-Id": "tablet-7"}


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())

    def test_create_then_retry_replays_without_duplicate(self):
        r1 = self.client.post("/work-orders", json=BODY, headers=HDR)
        r2 = self.client.post("/work-orders", json=BODY, headers=HDR)
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r1.json()["id"], r2.json()["id"])
        self.assertEqual(r2.headers.get("Idempotent-Replay"), "true")
        self.assertEqual(self.client.get("/health").json()["orders"], 1)

    def test_same_key_different_body_is_conflict(self):
        self.client.post("/work-orders", json=BODY, headers=HDR)
        changed = {**BODY, "priority": "critical"}
        r = self.client.post("/work-orders", json=changed, headers=HDR)
        self.assertEqual(r.status_code, 409)

    def test_missing_key_rejected(self):
        r = self.client.post("/work-orders", json=BODY)
        self.assertEqual(r.status_code, 400)

    def test_key_scoped_per_client(self):
        r1 = self.client.post("/work-orders", json=BODY, headers=HDR)
        other = {**HDR, "X-Client-Id": "tablet-9"}
        r2 = self.client.post("/work-orders", json=BODY, headers=other)
        self.assertNotEqual(r1.json()["id"], r2.json()["id"])
        self.assertEqual(self.client.get("/health").json()["orders"], 2)

    def test_validation_rejects_bad_asset_id(self):
        r = self.client.post("/work-orders",
                             json={**BODY, "asset_id": "not an asset"},
                             headers=HDR)
        self.assertEqual(r.status_code, 422)

    def test_get_roundtrip_and_404(self):
        oid = self.client.post("/work-orders", json=BODY, headers=HDR).json()["id"]
        self.assertEqual(self.client.get(f"/work-orders/{oid}").status_code, 200)
        self.assertEqual(self.client.get("/work-orders/nope").status_code, 404)


class StoreTests(unittest.TestCase):
    def test_in_progress_duplicate_and_ttl_expiry(self):
        now = [1000.0]
        store = IdempotencyStore(ttl_seconds=60, clock=lambda: now[0])
        fp = fingerprint(BODY)
        outcome, _ = store.claim("c1", "op", "key-0001", fp)
        self.assertEqual(outcome, "new")
        outcome, _ = store.claim("c1", "op", "key-0001", fp)
        self.assertEqual(outcome, "in_progress")
        store.complete("c1", "op", "key-0001", 201, {"id": "x"})
        outcome, rec = store.claim("c1", "op", "key-0001", fp)
        self.assertEqual(outcome, "replay")
        self.assertEqual(rec.response_body, {"id": "x"})
        now[0] += 61  # past TTL: key may be reused as a fresh intent
        outcome, _ = store.claim("c1", "op", "key-0001", fp)
        self.assertEqual(outcome, "new")

    def test_abandon_releases_failed_claim(self):
        store = IdempotencyStore()
        fp = fingerprint(BODY)
        store.claim("c1", "op", "key-0002", fp)
        store.abandon("c1", "op", "key-0002")
        outcome, _ = store.claim("c1", "op", "key-0002", fp)
        self.assertEqual(outcome, "new")


if __name__ == "__main__":
    unittest.main(verbosity=2)

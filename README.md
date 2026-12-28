# Web (FastAPI/React) Days 46-50

Daily engineering programs by **Mashhood Ali**. One real, tested program per day, industrial patterns, no toy examples.

## Programs

| Day | Program | What it does |
|---|---|---|
| 46 | [Idempotent Job-Submission API (FastAPI)](day-46-job-api/) | Safe client retries via Idempotency-Key, payload fingerprint conflict detection (409), strict validation with unknown fields rejected. |
| 48 | [Optimistic Mutation Queue (React)](day-48-optimistic-queue/) | Optimistic UI updates with per-entity serialisation, same-key retries with backoff, rollback and dependent-drop on permanent failure. Pure core tested with node:test, React component on top. |

## Day 46 design notes

Safe client retries via Idempotency-Key, payload fingerprint conflict detection (409), strict validation with unknown fields rejected.

**Verified run:**

```text
.....                                                                    [100%]
5 passed in 0.43s
```

![Day 46 actual test output](docs/screenshots/day-46-output.svg)

Run it:

```bash
cd day-46-job-api
pip install -r requirements.txt && pytest -q
```

## Day 48: Optimistic Mutation Queue (React)

[`day-48-optimistic-queue/`](day-48-optimistic-queue/) - the write path behind
a settings screen that must feel instant but never lie. The core
(`queue.mjs`) is framework-free: mutations for one entity are serialised,
retries reuse the same idempotency key with exponential backoff, and a
permanent failure rolls back to the last confirmed value and drops queued
mutations that were computed on top of the failed one. `App.jsx` is the thin
React layer over it.

![Day 48 actual test output](docs/screenshots/day-48-output.svg)

```bash
cd day-48-optimistic-queue
node --test
```

## Day 50: Idempotent Work-Order Intake API (FastAPI)

[`day-50-idempotent-intake/`](day-50-idempotent-intake/) - a maintenance
tablet on flaky plant Wi-Fi retries a "create work order" POST after a
timeout; without protection two crews get dispatched to one fault. Networks
give at-least-once delivery, so exactly-once *effect* comes from
receiver-side deduplication: the client sends one `Idempotency-Key` per
intent and reuses it on retries.

Research basis: the Stripe/IETF Idempotency-Key pattern - keys scoped by
(client, operation) so no client can replay another's key, a canonical
request fingerprint stored with the key (same key + different body is a
409 conflict, never a silent merge), in-progress duplicates get 409 with
`Retry-After` instead of starting duplicate work, and records expire after
a 24 h TTL. Sources: https://0x.run/idempotency-keys-reliable-apis and
https://dev.to/mamareza/idempotency-keys-done-right-exactly-once-effects-over-at-least-once-networks-18fg

The store is in-process for single-instance deployment; the same
claim/complete protocol maps onto a Postgres UNIQUE constraint for
multi-instance use. 8 tests pass (create/replay without duplicate,
conflict, missing key, per-client scoping, validation, in-progress, TTL).

![Day 50 actual test output](docs/screenshots/day-50-output.svg)

```bash
cd day-50-idempotent-intake
pip install -r requirements.txt httpx
python3 -m unittest -v
uvicorn app:app --reload
```

## Contributors

- **Mashhood Ali** ([@MASHHOOD2019](https://github.com/MASHHOOD2019)) - author and maintainer.

## License

MIT. See [LICENSE](LICENSE).

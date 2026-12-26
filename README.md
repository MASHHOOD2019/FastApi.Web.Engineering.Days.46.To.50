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

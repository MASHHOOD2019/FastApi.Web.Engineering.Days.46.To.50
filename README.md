# Web (FastAPI/React) Days 46-50

Daily engineering programs by **Mashhood Ali**. One real, tested program per day, industrial patterns, no toy examples.

## Programs

| Day | Program | What it does |
|---|---|---|
| 46 | [Idempotent Job-Submission API (FastAPI)](day-46-job-api/) | Safe client retries via Idempotency-Key, payload fingerprint conflict detection (409), strict validation with unknown fields rejected. |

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

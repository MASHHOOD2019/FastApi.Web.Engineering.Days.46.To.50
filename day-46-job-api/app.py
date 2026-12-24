# Author: Mashhood Ali
"""Idempotent job-submission API. Clients retry safely: the same
Idempotency-Key with the same payload returns the original job instead of
creating a duplicate; the same key with a different payload is a 409.
Validation is strict (unknown fields rejected) so bad input fails loudly."""
from __future__ import annotations
import hashlib, json, threading, uuid
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="Job API", version="1.0.0")

class JobIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,63}$")
    payload: dict
    priority: int = Field(default=5, ge=1, le=10)

class JobOut(BaseModel):
    id: str; kind: str; priority: int; status: str

_store: dict[str, JobOut] = {}
_keys: dict[str, tuple[str, str]] = {}  # idempotency key -> (fingerprint, job id)
_lock = threading.Lock()

@app.get("/health")
def health(): return {"status": "ok", "jobs": len(_store)}

@app.post("/jobs", response_model=JobOut, status_code=201)
def create_job(job: JobIn, idempotency_key: str = Header(min_length=8, max_length=128)):
    fingerprint = hashlib.sha256(
        json.dumps(job.model_dump(), sort_keys=True).encode()).hexdigest()
    with _lock:
        seen = _keys.get(idempotency_key)
        if seen:
            if seen[0] != fingerprint:
                raise HTTPException(409, "Idempotency-Key reused with different payload")
            return _store[seen[1]]
        out = JobOut(id=str(uuid.uuid4()), kind=job.kind,
                     priority=job.priority, status="queued")
        _store[out.id] = out
        _keys[idempotency_key] = (fingerprint, out.id)
        return out

@app.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str):
    job = _store.get(job_id)
    if job is None: raise HTTPException(404, "job not found")
    return job

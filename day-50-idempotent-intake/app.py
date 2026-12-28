"""Idempotent work-order intake API (FastAPI).

Industrial problem: a maintenance tablet on flaky plant Wi-Fi retries a
"create work order" POST after a timeout. Without protection the retry
creates a second work order and two crews get dispatched to one fault.
Networks give at-least-once delivery; exactly-once *effect* comes from
receiver-side deduplication with an idempotency key.

Design (Stripe/IETF Idempotency-Key pattern):
  * The client generates one key per *intent* and reuses it on retries.
  * Keys are scoped by (client_id, operation): one client can never
    replay or squat on another client's key.
  * A canonical request fingerprint is stored with the key. Same key +
    same body replays the original response; same key + different body
    is a 409 conflict, never a silent merge of two intentions.
  * A duplicate arriving while the first request is still in progress
    gets 409 with a retry hint instead of starting duplicate work.
  * Records expire after a TTL (default 24 h) so the store is bounded;
    the clock is injected so expiry is deterministically testable.

The store here is in-process for a single-instance deployment; the same
claim/complete protocol maps onto a UNIQUE constraint in Postgres for
multi-instance use (noted in the README, not faked here).
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class Priority(str, Enum):
    low = "low"
    normal = "normal"
    high = "high"
    critical = "critical"


class WorkOrderIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    asset_id: str = Field(pattern=r"^[A-Z]{2,4}-\d{2,6}$")
    priority: Priority = Priority.normal
    description: str = Field(default="", max_length=2000)


def fingerprint(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass
class _Record:
    fingerprint: str
    created_at: float
    status: str = "in_progress"          # in_progress | completed
    response_status: int = 0
    response_body: dict = field(default_factory=dict)


class IdempotencyStore:
    """Thread-safe claim/complete store with TTL expiry."""

    def __init__(self, ttl_seconds: float = 24 * 3600,
                 clock: Callable[[], float] = time.time) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str, str], _Record] = {}

    def claim(self, client_id: str, operation: str, key: str,
              fp: str) -> tuple[str, Optional[_Record]]:
        """Returns (outcome, record): new | replay | conflict | in_progress."""
        scope = (client_id, operation, key)
        now = self._clock()
        with self._lock:
            self._expire(now)
            rec = self._records.get(scope)
            if rec is None:
                rec = _Record(fingerprint=fp, created_at=now)
                self._records[scope] = rec
                return "new", rec
            if rec.fingerprint != fp:
                return "conflict", rec
            if rec.status == "in_progress":
                return "in_progress", rec
            return "replay", rec

    def complete(self, client_id: str, operation: str, key: str,
                 status: int, body: dict) -> None:
        with self._lock:
            rec = self._records[(client_id, operation, key)]
            rec.status = "completed"
            rec.response_status = status
            rec.response_body = body

    def abandon(self, client_id: str, operation: str, key: str) -> None:
        """Release a claim whose work failed, so a retry may proceed."""
        with self._lock:
            self._records.pop((client_id, operation, key), None)

    def _expire(self, now: float) -> None:
        dead = [s for s, r in self._records.items()
                if now - r.created_at > self._ttl]
        for s in dead:
            del self._records[s]


def create_app(store: Optional[IdempotencyStore] = None) -> FastAPI:
    app = FastAPI(title="Idempotent Work-Order Intake", version="1.0.0")
    store = store or IdempotencyStore()
    orders: dict[str, dict] = {}
    orders_lock = threading.Lock()

    @app.post("/work-orders", status_code=201)
    def create_work_order(payload: WorkOrderIn, request: Request,
                          idempotency_key: Optional[str] = Header(default=None),
                          x_client_id: str = Header(default="anonymous")):
        if not idempotency_key or len(idempotency_key) < 8:
            raise HTTPException(400, "Idempotency-Key header (min 8 chars) required")
        fp = fingerprint(payload.model_dump(mode="json"))
        outcome, rec = store.claim(x_client_id, "create_work_order",
                                   idempotency_key, fp)
        if outcome == "conflict":
            raise HTTPException(409, "Idempotency-Key already used with a different request body")
        if outcome == "in_progress":
            return JSONResponse(status_code=409,
                                content={"detail": "request in progress, retry shortly"},
                                headers={"Retry-After": "1"})
        if outcome == "replay":
            assert rec is not None
            return JSONResponse(status_code=rec.response_status,
                                content=rec.response_body,
                                headers={"Idempotent-Replay": "true"})
        try:
            order = {"id": uuid.uuid4().hex[:12], "status": "open",
                     **payload.model_dump(mode="json")}
            with orders_lock:
                orders[order["id"]] = order
        except Exception:
            store.abandon(x_client_id, "create_work_order", idempotency_key)
            raise
        store.complete(x_client_id, "create_work_order", idempotency_key, 201, order)
        return JSONResponse(status_code=201, content=order)

    @app.get("/work-orders/{order_id}")
    def get_work_order(order_id: str):
        with orders_lock:
            order = orders.get(order_id)
        if order is None:
            raise HTTPException(404, "work order not found")
        return order

    @app.get("/health")
    def health():
        return {"status": "ok", "orders": len(orders)}

    return app


app = create_app()

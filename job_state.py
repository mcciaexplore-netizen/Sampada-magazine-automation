"""Upstash Redis-backed job status, replacing job.json plus the in-memory `_active_jobs`
set that the old threading-based backend relied on.

Everything else that used to be a local JSON file (app_state.json, google_state.json)
still is one: it round-trips through Vercel Blob the same way manifest.csv does, because
nothing but this one piece of state is written by multiple concurrent invocations. The
1-click automation job *is* written concurrently -- one call per article, via QStash --
so its "how many articles are done" counter and "has finalize already run" flag need a
real atomic store. Redis is shared across every serverless instance, so job status also
survives a redeploy or a request landing on a different cold start, unlike the old
in-memory set.

Requires REST credentials for an Upstash Redis database. Vercel's "Upstash for Redis"
Marketplace integration injects these as KV_REST_API_URL / KV_REST_API_TOKEN (the
Vercel KV naming); a standalone Upstash integration instead uses
UPSTASH_REDIS_REST_URL / UPSTASH_REDIS_REST_TOKEN. Either pair works.

For local development (no Upstash credentials and not running on Vercel), this falls
back to an in-process dict, since the local dev server is a single long-lived process
and articles are processed one request at a time rather than via concurrent QStash
calls -- no shared, cross-process atomic store is needed.
"""
from __future__ import annotations

import json
import os
import time

USE_REDIS = bool(
    os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL")
) or bool(os.environ.get("VERCEL"))

_client = None
_local_store: dict[str, str] = {}


def _redis():
    global _client
    if _client is None:
        from upstash_redis import Redis

        url = os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ["KV_REST_API_URL"]
        token = os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ["KV_REST_API_TOKEN"]
        _client = Redis(url, token)
    return _client


def _raw_get(key: str) -> str | None:
    if not USE_REDIS:
        return _local_store.get(key)
    return _redis().get(key)


def _raw_set(key: str, value: str) -> None:
    if not USE_REDIS:
        _local_store[key] = value
        return
    _redis().set(key, value)


def _raw_incr(key: str) -> int:
    if not USE_REDIS:
        value = int(_local_store.get(key, 0)) + 1
        _local_store[key] = str(value)
        return value
    return _redis().incr(key)


def _raw_set_nx(key: str, value: str) -> bool:
    if not USE_REDIS:
        if key in _local_store:
            return False
        _local_store[key] = value
        return True
    return bool(_redis().set(key, value, nx=True))


def _raw_delete(key: str) -> None:
    if not USE_REDIS:
        _local_store.pop(key, None)
        return
    _redis().delete(key)


def _get_json(key: str) -> dict | None:
    raw = _raw_get(key)
    return json.loads(raw) if raw else None


def _set_json(key: str, value: dict) -> None:
    _raw_set(key, json.dumps(value))


# --- 1-click automation job status (replaces job.json + the in-memory _active_jobs set) ---
#
# "completed" is kept as its own atomic counter (not a field inside the JSON job blob)
# because multiple per-article worker calls increment it concurrently; a single
# read-modify-write JSON blob would lose updates under that concurrency.

def start_job(issue_key: str, total: int) -> None:
    _set_json(f"issue:{issue_key}:job", {"status": "running", "started": time.time(), "total": total})
    _raw_set(f"issue:{issue_key}:job_completed", "0")
    _raw_delete(f"issue:{issue_key}:job_finalized")


def get_job(issue_key: str) -> dict | None:
    job = _get_json(f"issue:{issue_key}:job")
    if job is None:
        return None
    completed = _raw_get(f"issue:{issue_key}:job_completed")
    job["completed"] = int(completed) if completed is not None else 0
    return job


def mark_job_article_done(issue_key: str) -> int:
    """Atomically bump the completed count and return the new value."""
    return _raw_incr(f"issue:{issue_key}:job_completed")


def mark_job_failed(issue_key: str, error: str) -> None:
    job = get_job(issue_key) or {}
    job.update(status="error", error=error)
    _set_json(f"issue:{issue_key}:job", job)


def mark_job_done(issue_key: str, result: dict) -> None:
    job = get_job(issue_key) or {}
    job.update(status="done", result=result)
    _set_json(f"issue:{issue_key}:job", job)


def try_acquire_finalize_lock(issue_key: str) -> bool:
    """True for exactly one caller per job: guards the tail step (Excel + Google publish)
    against running twice when two article workers finish at nearly the same instant."""
    return _raw_set_nx(f"issue:{issue_key}:job_finalized", "1")

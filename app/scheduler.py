"""Durable publication queue with leases, retries, and a permanent attempt log."""

import re
from datetime import datetime, timedelta, timezone

from app.db import get_db
from app.platforms import PublishResult, get_connector

MAX_ATTEMPTS = 5
LEASE_SECONDS = 120


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("A timezone-aware date is required.")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def schedule_target(target_id: int, scheduled_at: datetime) -> int:
    """Create a durable, idempotent job for one authorized platform account."""
    timestamp = _iso(scheduled_at)
    now = _iso(datetime.now(timezone.utc))
    connection = get_db()
    target = connection.execute(
        "SELECT t.id, t.status, t.platform AS target_platform, a.platform AS account_platform, a.status AS account_status "
        "FROM publication_targets t JOIN social_accounts a ON a.id = t.account_id WHERE t.id = ?",
        (target_id,),
    ).fetchone()
    if target is None:
        raise LookupError("Publication target does not exist.")
    if target["account_platform"] != target["target_platform"]:
        raise ValueError("The selected account does not support this target platform.")
    if target["account_status"] != "connected":
        raise ValueError("The social account must be connected before scheduling.")
    if target["status"] in {"processing", "published", "cancelled"}:
        raise ValueError("This publication target cannot be scheduled in its current state.")
    key = f"opensocial-target-{target_id}"
    with connection:
        connection.execute(
            "INSERT INTO publication_jobs (target_id, idempotency_key, scheduled_at, next_attempt_at, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(target_id) DO UPDATE SET "
            "scheduled_at = excluded.scheduled_at, next_attempt_at = excluded.next_attempt_at, "
            "status = 'queued', attempts = 0, lease_until = NULL, last_error = NULL, updated_at = excluded.updated_at",
            (target_id, key, timestamp, timestamp, now, now),
        )
        connection.execute(
            "UPDATE publication_targets SET status = 'scheduled', updated_at = ? WHERE id = ?", (now, target_id)
        )
    row = connection.execute("SELECT id FROM publication_jobs WHERE target_id = ?", (target_id,)).fetchone()
    return row["id"]


def _claim_due_job(now: datetime):
    connection = get_db()
    now_text = _iso(now)
    lease_until = _iso(now + timedelta(seconds=LEASE_SECONDS))
    connection.execute("BEGIN IMMEDIATE")
    try:
        row = connection.execute(
            "SELECT j.*, t.post_id, t.account_id, t.platform, p.content, a.platform_account_id, "
            "a.account_label, a.status AS account_status, a.token_ciphertext "
            "FROM publication_jobs j JOIN publication_targets t ON t.id = j.target_id "
            "JOIN posts p ON p.id = t.post_id JOIN social_accounts a ON a.id = t.account_id "
            "WHERE ((j.status IN ('queued', 'retry') AND j.next_attempt_at <= ?) "
            "OR (j.status = 'processing' AND j.lease_until <= ?)) "
            "ORDER BY j.next_attempt_at, j.id LIMIT 1",
            (now_text, now_text),
        ).fetchone()
        if row is None:
            connection.commit()
            return None
        if row["status"] == "processing":
            connection.execute(
                "UPDATE publication_attempts SET finished_at = ?, result = 'retry', "
                "error_summary = 'Worker lease expired before confirmation.' "
                "WHERE job_id = ? AND result = 'running'",
                (now_text, row["id"]),
            )
        attempt = row["attempts"] + 1
        connection.execute(
            "UPDATE publication_jobs SET status = 'processing', attempts = ?, lease_until = ?, updated_at = ? WHERE id = ?",
            (attempt, lease_until, now_text, row["id"]),
        )
        connection.execute(
            "UPDATE publication_targets SET status = 'processing', updated_at = ? WHERE id = ?",
            (now_text, row["target_id"]),
        )
        connection.execute(
            "INSERT INTO publication_attempts (job_id, attempt_number, started_at, result) VALUES (?, ?, ?, 'running')",
            (row["id"], attempt, now_text),
        )
        connection.commit()
        return dict(row) | {"attempt_number": attempt}
    except Exception:
        connection.rollback()
        raise


def _summary(error: Exception) -> str:
    # Never persist response headers, token values, or complete HTTP bodies.
    message = " ".join(str(error).split())
    message = re.sub(r"(?i)\b(?:bearer|dpop)\s+[A-Za-z0-9._~+/-]+=*", "[redacted]", message)
    message = re.sub(r"(?i)(access_token|refresh_token|client_secret|authorization)\s*[:=]\s*[^\s,;]+", r"\1=[redacted]", message)
    return f"{type(error).__name__}: {message[:300]}"


def run_once(now: datetime | None = None) -> bool:
    """Run one due job; return False when the durable queue is empty."""
    now = now or datetime.now(timezone.utc)
    job = _claim_due_job(now)
    if job is None:
        return False
    connection = get_db()
    finished = _iso(datetime.now(timezone.utc))
    try:
        if job["account_status"] != "connected":
            raise RuntimeError("The social account needs to be reconnected.")
        connector = get_connector(job["platform"])
        account = {
            "id": job["account_id"],
            "platform_account_id": job["platform_account_id"],
            "account_label": job["account_label"],
            "token_ciphertext": job["token_ciphertext"],
        }
        result = connector.publish(
            account=account,
            content=job["content"],
            idempotency_key=job["idempotency_key"],
        )
        if not isinstance(result, PublishResult) or not result.remote_post_id:
            raise RuntimeError("Connector did not return a confirmed remote post ID.")
    except Exception as error:
        error_summary = _summary(error)
        terminal = job["attempt_number"] >= MAX_ATTEMPTS
        next_time = _iso(now + timedelta(seconds=min(3600, 30 * (2 ** (job["attempt_number"] - 1)))))
        status = "failed" if terminal else "retry"
        with connection:
            connection.execute(
                "UPDATE publication_jobs SET status = ?, next_attempt_at = ?, lease_until = NULL, last_error = ?, updated_at = ? WHERE id = ?",
                (status, next_time, error_summary, finished, job["id"]),
            )
            connection.execute(
                "UPDATE publication_targets SET status = ?, updated_at = ? WHERE id = ?",
                ("failed" if terminal else "scheduled", finished, job["target_id"]),
            )
            connection.execute(
                "UPDATE publication_attempts SET finished_at = ?, result = ?, error_summary = ? WHERE job_id = ? AND attempt_number = ?",
                (finished, status, error_summary, job["id"], job["attempt_number"]),
            )
        return True

    with connection:
        connection.execute(
            "UPDATE publication_jobs SET status = 'succeeded', lease_until = NULL, last_error = NULL, remote_post_id = ?, updated_at = ? WHERE id = ?",
            (result.remote_post_id, finished, job["id"]),
        )
        connection.execute(
            "UPDATE publication_targets SET status = 'published', remote_post_id = ?, updated_at = ? WHERE id = ?",
            (result.remote_post_id, finished, job["target_id"]),
        )
        connection.execute(
            "UPDATE publication_attempts SET finished_at = ?, result = 'succeeded', remote_post_id = ? WHERE job_id = ? AND attempt_number = ?",
            (finished, result.remote_post_id, job["id"], job["attempt_number"]),
        )
    return True


def run_forever(poll_seconds: float = 2.0) -> None:
    """Run as a dedicated process; the browser is not involved in execution."""
    import time
    from flask import current_app

    app = current_app._get_current_object()
    while True:
        with app.app_context():
            handled = run_once()
        if not handled:
            time.sleep(poll_seconds)

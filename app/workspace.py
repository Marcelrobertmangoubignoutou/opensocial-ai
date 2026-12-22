"""Read-only workspace pages backed by persisted application state."""

from flask import Blueprint, render_template, session

from app.db import get_db
from app.platforms.base import registered_platforms

workspace_bp = Blueprint("workspace", __name__)

PLATFORM_NAMES = {
    "facebook": "Facebook Pages",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "youtube": "YouTube",
    "x": "X",
    "bluesky": "Bluesky",
    "linkedin": "LinkedIn",
    "threads": "Threads",
    "pinterest": "Pinterest",
    "reddit": "Reddit",
    "telegram": "Telegram",
}


@workspace_bp.get("/accounts")
def accounts():
    accounts = get_db().execute(
        "SELECT id, platform, platform_account_id, account_label, status, updated_at "
        "FROM social_accounts WHERE owner_id = ? ORDER BY platform, account_label", (session["user_id"],)
    ).fetchall()
    active_connectors = registered_platforms()
    platforms = [
        {"key": key, "name": name, "available": key in active_connectors}
        for key, name in PLATFORM_NAMES.items()
    ]
    return render_template("workspace/accounts.html", accounts=accounts, platforms=platforms)


@workspace_bp.get("/calendar")
def calendar():
    publications = get_db().execute(
        "SELECT j.id, j.scheduled_at, j.status AS job_status, j.last_error, "
        "t.status AS target_status, t.platform, p.title, a.account_label "
        "FROM publication_jobs j JOIN publication_targets t ON t.id = j.target_id "
        "JOIN posts p ON p.id = t.post_id JOIN social_accounts a ON a.id = t.account_id "
        "WHERE a.owner_id = ? AND j.status IN ('queued', 'retry', 'processing') "
        "ORDER BY j.scheduled_at, j.id"
    , (session["user_id"],)).fetchall()
    return render_template("workspace/calendar.html", publications=publications, platform_names=PLATFORM_NAMES)


@workspace_bp.get("/history")
def history():
    attempts = get_db().execute(
        "SELECT pa.id, pa.attempt_number, pa.started_at, pa.finished_at, pa.result, "
        "pa.remote_post_id, pa.error_summary, p.title, t.platform, a.account_label, j.scheduled_at "
        "FROM publication_attempts pa JOIN publication_jobs j ON j.id = pa.job_id "
        "JOIN publication_targets t ON t.id = j.target_id JOIN posts p ON p.id = t.post_id "
        "JOIN social_accounts a ON a.id = t.account_id "
        "WHERE a.owner_id = ? ORDER BY pa.started_at DESC, pa.id DESC LIMIT 200"
    , (session["user_id"],)).fetchall()
    return render_template("workspace/history.html", attempts=attempts, platform_names=PLATFORM_NAMES)

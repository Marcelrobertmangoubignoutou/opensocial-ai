from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.db import get_db
from app.platforms import PublishResult, clear_connectors, register_connector
from app.scheduler import run_once, schedule_target


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "SECRET_KEY": "scheduler-test-secret", "DATABASE": str(tmp_path / "scheduler.sqlite3")})


@pytest.fixture(autouse=True)
def reset_connectors():
    clear_connectors()
    yield
    clear_connectors()


def _target(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO posts (title, content, platform, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                   ("Titre", "Contenu prévu", "bluesky", "now", "now"))
        post_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute("INSERT INTO social_accounts (platform, platform_account_id, account_label, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                   ("test-network", "account-1", "Compte de test", "now", "now"))
        account_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute("INSERT INTO publication_targets (post_id, account_id, platform, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                   (post_id, account_id, "test-network", "now", "now"))
        db.commit()
        return db.execute("SELECT id FROM publication_targets").fetchone()[0]


def test_due_job_is_published_only_after_connector_returns_remote_id(app):
    target_id = _target(app)

    class Connector:
        platform = "test-network"

        def publish(self, *, account, content, idempotency_key):
            assert account["platform_account_id"] == "account-1"
            assert content == "Contenu prévu"
            assert idempotency_key == f"opensocial-target-{target_id}"
            return PublishResult(remote_post_id="remote-123", permalink="https://example.invalid/posts/remote-123")

    register_connector(Connector())
    with app.app_context():
        job_id = schedule_target(target_id, datetime.now(timezone.utc) - timedelta(seconds=1))
        assert run_once()
        db = get_db()
        assert tuple(db.execute("SELECT status, remote_post_id FROM publication_jobs WHERE id = ?", (job_id,)).fetchone()) == ("succeeded", "remote-123")
        assert tuple(db.execute("SELECT status, remote_post_id FROM publication_targets WHERE id = ?", (target_id,)).fetchone()) == ("published", "remote-123")
        assert tuple(db.execute("SELECT result, remote_post_id FROM publication_attempts WHERE job_id = ?", (job_id,)).fetchone()) == ("succeeded", "remote-123")


def test_future_job_is_not_claimed(app):
    target_id = _target(app)
    with app.app_context():
        schedule_target(target_id, datetime.now(timezone.utc) + timedelta(hours=1))
        assert run_once() is False


def test_failed_connector_is_logged_and_never_marked_published(app):
    target_id = _target(app)

    class Connector:
        platform = "test-network"

        def publish(self, **_kwargs):
            raise RuntimeError("remote service unavailable")

    register_connector(Connector())
    with app.app_context():
        job_id = schedule_target(target_id, datetime.now(timezone.utc) - timedelta(seconds=1))
        assert run_once()
        db = get_db()
        job = db.execute("SELECT status, remote_post_id, last_error FROM publication_jobs WHERE id = ?", (job_id,)).fetchone()
        assert job["status"] == "retry"
        assert job["remote_post_id"] is None
        assert "remote service unavailable" in job["last_error"]
        assert db.execute("SELECT status FROM publication_targets WHERE id = ?", (target_id,)).fetchone()[0] == "scheduled"
        assert db.execute("SELECT result FROM publication_attempts WHERE job_id = ?", (job_id,)).fetchone()[0] == "retry"


def test_missing_connector_fails_closed(app):
    target_id = _target(app)
    with app.app_context():
        job_id = schedule_target(target_id, datetime.now(timezone.utc) - timedelta(seconds=1))
        assert run_once()
        db = get_db()
        assert db.execute("SELECT status FROM publication_jobs WHERE id = ?", (job_id,)).fetchone()[0] == "retry"
        assert db.execute("SELECT remote_post_id FROM publication_targets WHERE id = ?", (target_id,)).fetchone()[0] is None


def test_schedule_requires_timezone_aware_time(app):
    target_id = _target(app)
    with app.app_context(), pytest.raises(ValueError, match="timezone-aware"):
        schedule_target(target_id, datetime.now())


def test_reprogramming_target_reuses_one_job(app):
    target_id = _target(app)
    with app.app_context():
        first = schedule_target(target_id, datetime.now(timezone.utc) + timedelta(minutes=30))
        second = schedule_target(target_id, datetime.now(timezone.utc) + timedelta(minutes=45))
        assert first == second
        assert get_db().execute("SELECT COUNT(*) FROM publication_jobs").fetchone()[0] == 1

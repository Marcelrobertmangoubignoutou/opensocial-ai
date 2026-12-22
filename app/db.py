"""SQLite connection and schema helpers."""

import sqlite3

from flask import current_app, g


def get_db():
    if "db" not in g:
        database = current_app.config["DATABASE"]
        connection = sqlite3.connect(database, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        get_db().executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
                content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 10000),
                platform TEXT NOT NULL CHECK(platform IN ('facebook', 'x', 'bluesky')),
                status TEXT NOT NULL DEFAULT 'draft'
                    CHECK(status IN ('draft', 'scheduled', 'processing', 'published', 'failed')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            ;
            CREATE TABLE IF NOT EXISTS media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL DEFAULT 1,
                original_name TEXT NOT NULL,
                stored_name TEXT NOT NULL UNIQUE,
                media_type TEXT NOT NULL CHECK(media_type IN ('image', 'video')),
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL CHECK(size_bytes > 0),
                sha256 TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'upload' CHECK(source IN ('upload', 'ai')),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS post_media (
                post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
                media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE CASCADE,
                position INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (post_id, media_id)
            );
            CREATE TABLE IF NOT EXISTS post_variants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
                platform TEXT NOT NULL,
                content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 10000),
                updated_at TEXT NOT NULL,
                UNIQUE(post_id, platform)
            );
            CREATE TABLE IF NOT EXISTS connection_flows (
                id TEXT PRIMARY KEY,
                owner_id INTEGER NOT NULL,
                platform TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending', 'authorized', 'failed')),
                authorization_url TEXT,
                account_id INTEGER,
                error_summary TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS social_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL DEFAULT 1,
                platform TEXT NOT NULL,
                platform_account_id TEXT NOT NULL,
                account_label TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'connected'
                    CHECK(status IN ('connected', 'reconnect_required', 'revoked')),
                token_ciphertext BLOB,
                token_expires_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(owner_id, platform, platform_account_id)
            );
            CREATE TABLE IF NOT EXISTS publication_targets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
                account_id INTEGER NOT NULL REFERENCES social_accounts(id) ON DELETE CASCADE,
                platform TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'scheduled'
                    CHECK(status IN ('scheduled', 'processing', 'published', 'failed', 'cancelled')),
                remote_post_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(post_id, account_id)
            );
            CREATE TABLE IF NOT EXISTS publication_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_id INTEGER NOT NULL UNIQUE REFERENCES publication_targets(id) ON DELETE CASCADE,
                idempotency_key TEXT NOT NULL UNIQUE,
                scheduled_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued', 'processing', 'retry', 'succeeded', 'failed', 'cancelled')),
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT NOT NULL,
                lease_until TEXT,
                last_error TEXT,
                remote_post_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_publication_jobs_due
                ON publication_jobs(status, next_attempt_at, lease_until);
            CREATE TABLE IF NOT EXISTS publication_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES publication_jobs(id) ON DELETE CASCADE,
                attempt_number INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                result TEXT NOT NULL CHECK(result IN ('running', 'succeeded', 'retry', 'failed')),
                remote_post_id TEXT,
                error_summary TEXT,
                UNIQUE(job_id, attempt_number)
            );
            CREATE INDEX IF NOT EXISTS idx_media_created_at ON media(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_post_media_media_id ON post_media(media_id);
            """
        )
        for table, column in (("posts", "owner_id"), ("media", "owner_id")):
            columns = {row["name"] for row in get_db().execute(f"PRAGMA table_info({table})").fetchall()}
            if column not in columns:
                get_db().execute(f"ALTER TABLE {table} ADD COLUMN {column} INTEGER NOT NULL DEFAULT 1")
        get_db().execute("CREATE INDEX IF NOT EXISTS idx_posts_owner_updated ON posts(owner_id, updated_at DESC)")
        get_db().execute("CREATE INDEX IF NOT EXISTS idx_media_owner_created ON media(owner_id, created_at DESC)")
        get_db().commit()

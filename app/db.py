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
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
            CREATE INDEX IF NOT EXISTS idx_media_created_at ON media(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_post_media_media_id ON post_media(media_id);
            """
        )
        get_db().commit()

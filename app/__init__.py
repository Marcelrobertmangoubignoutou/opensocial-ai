"""Application factory for OpenSocial AI."""

import os
import secrets
from hmac import compare_digest

from flask import Flask, abort, redirect, render_template, request, session, url_for

from app.auth import auth_bp
from app.db import init_db
from app.media import media_bp, studio_bp
from app.posts import posts_bp
from app.platforms import registered_platforms, register_connector
from app.platforms.bluesky import BlueskyConnector
from app.social import social_bp
from app.workspace import workspace_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("OPENSOCIAL_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.environ.get("OPENSOCIAL_DATABASE", os.path.join(app.instance_path, "opensocial.sqlite3")),
        MEDIA_STORAGE_DIR=os.environ.get("OPENSOCIAL_MEDIA_DIR", os.path.join(app.instance_path, "uploads")),
        MEDIA_MAX_IMAGE_BYTES=int(os.environ.get("OPENSOCIAL_MAX_IMAGE_BYTES", 10 * 1024 * 1024)),
        MEDIA_MAX_VIDEO_BYTES=int(os.environ.get("OPENSOCIAL_MAX_VIDEO_BYTES", 100 * 1024 * 1024)),
        MEDIA_MAX_IMAGE_PIXELS=int(os.environ.get("OPENSOCIAL_MAX_IMAGE_PIXELS", 40_000_000)),
        MEDIA_MAX_PER_POST=int(os.environ.get("OPENSOCIAL_MAX_MEDIA_PER_POST", 5)),
        MAX_CONTENT_LENGTH=int(os.environ.get("OPENSOCIAL_MAX_REQUEST_BYTES", 110 * 1024 * 1024)),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    init_db(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(posts_bp)
    app.register_blueprint(media_bp)
    app.register_blueprint(studio_bp)
    app.register_blueprint(workspace_bp)
    app.register_blueprint(social_bp)
    if "bluesky" not in registered_platforms():
        register_connector(BlueskyConnector())

    @app.errorhandler(413)
    def request_too_large(_error):
        return render_template("error.html", message="Le téléversement dépasse la taille maximale autorisée."), 413

    @app.context_processor
    def inject_csrf_token():
        def csrf_token():
            token = session.get("_csrf_token")
            if token is None:
                token = secrets.token_urlsafe(32)
                session["_csrf_token"] = token
            return token

        return {"csrf_token": csrf_token}

    @app.before_request
    def protect_post_requests():
        if request.method == "POST":
            expected = session.get("_csrf_token", "")
            submitted = request.form.get("_csrf_token", "")
            if not expected or not submitted or not compare_digest(expected, submitted):
                abort(400, description="Jeton de formulaire invalide ou manquant.")

    @app.before_request
    def require_user_session():
        if request.endpoint in {"auth.login", "auth.register", "static"}:
            return None
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        return None

    @app.context_processor
    def inject_current_user():
        user_id = session.get("user_id")
        current_user = None
        if user_id:
            from app.db import get_db
            current_user = get_db().execute("SELECT id, email FROM users WHERE id = ?", (user_id,)).fetchone()
        connected_accounts = 0
        if current_user:
            connected_accounts = get_db().execute("SELECT COUNT(*) FROM social_accounts WHERE owner_id = ? AND status = 'connected'", (user_id,)).fetchone()[0]
        return {"current_user": current_user, "connected_accounts": connected_accounts}

    @app.get("/")
    def index():
        from app.db import get_db

        posts = get_db().execute(
            "SELECT id, title, platform, status, updated_at FROM posts WHERE owner_id = ? ORDER BY updated_at DESC LIMIT 5",
            (session["user_id"],),
        ).fetchall()
        db = get_db()
        totals = {
            "drafts": db.execute("SELECT COUNT(*) FROM posts WHERE owner_id = ? AND status = 'draft'", (session["user_id"],)).fetchone()[0],
            "scheduled": db.execute("SELECT COUNT(*) FROM publication_jobs j JOIN publication_targets t ON t.id = j.target_id JOIN social_accounts a ON a.id = t.account_id WHERE a.owner_id = ? AND j.status IN ('queued', 'retry')", (session["user_id"],)).fetchone()[0],
            "published": db.execute("SELECT COUNT(*) FROM publication_targets t JOIN social_accounts a ON a.id = t.account_id WHERE a.owner_id = ? AND t.status = 'published'", (session["user_id"],)).fetchone()[0],
            "accounts": db.execute("SELECT COUNT(*) FROM social_accounts WHERE owner_id = ? AND status = 'connected'", (session["user_id"],)).fetchone()[0],
        }
        return render_template("index.html", recent_posts=posts, totals=totals)

    return app

"""Application factory for OpenSocial AI."""

import os
import secrets
from hmac import compare_digest

from flask import Flask, abort, render_template, request, session

from app.db import init_db
from app.posts import posts_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("OPENSOCIAL_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.environ.get("OPENSOCIAL_DATABASE", os.path.join(app.instance_path, "opensocial.sqlite3")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    init_db(app)
    app.register_blueprint(posts_bp)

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

    @app.get("/")
    def index():
        from app.db import get_db

        posts = get_db().execute(
            "SELECT id, title, platform, status, updated_at FROM posts WHERE status = 'draft' ORDER BY updated_at DESC LIMIT 5"
        ).fetchall()
        total = get_db().execute("SELECT COUNT(*) FROM posts WHERE status = 'draft'").fetchone()[0]
        return render_template("index.html", recent_posts=posts, total_posts=total)

    return app

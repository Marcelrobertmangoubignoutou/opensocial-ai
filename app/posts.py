"""Draft post routes and input validation."""

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.db import get_db

posts_bp = Blueprint("posts", __name__, url_prefix="/posts")
PLATFORMS = {"facebook": "Facebook Pages", "x": "X", "bluesky": "Bluesky"}
STATUSES = {"draft": "Brouillon", "scheduled": "Programmé", "processing": "En traitement", "published": "Publié", "failed": "Échec"}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _validated_form():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    platform = request.form.get("platform", "").strip().lower()
    errors = {}
    if not title:
        errors["title"] = "Ajoutez un titre."
    elif len(title) > 120:
        errors["title"] = "Le titre doit contenir au maximum 120 caractères."
    if not content:
        errors["content"] = "Ajoutez le texte de la publication."
    elif len(content) > 10000:
        errors["content"] = "Le texte doit contenir au maximum 10 000 caractères."
    if platform not in PLATFORMS:
        errors["platform"] = "Choisissez un réseau social proposé."
    return {"title": title, "content": content, "platform": platform}, errors


def _get_post(post_id):
    post = get_db().execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
    if post is None:
        abort(404)
    return post


@posts_bp.get("")
def list_posts():
    posts = get_db().execute("SELECT * FROM posts ORDER BY updated_at DESC, id DESC").fetchall()
    return render_template("posts/list.html", posts=posts, platforms=PLATFORMS, statuses=STATUSES)


@posts_bp.route("/new", methods=["GET", "POST"])
def create_post():
    values = {"title": "", "content": "", "platform": "facebook"}
    errors = {}
    if request.method == "POST":
        values, errors = _validated_form()
        if not errors:
            now = _now()
            cursor = get_db().execute(
                "INSERT INTO posts (title, content, platform, status, created_at, updated_at) VALUES (?, ?, ?, 'draft', ?, ?)",
                (values["title"], values["content"], values["platform"], now, now),
            )
            get_db().commit()
            flash("Brouillon enregistré.", "success")
            return redirect(url_for("posts.detail", post_id=cursor.lastrowid))
    return render_template("posts/form.html", values=values, errors=errors, platforms=PLATFORMS, page_title="Créer un brouillon"), 400 if errors else 200


@posts_bp.get("/<int:post_id>")
def detail(post_id):
    return render_template("posts/detail.html", post=_get_post(post_id), platforms=PLATFORMS, statuses=STATUSES)


@posts_bp.route("/<int:post_id>/edit", methods=["GET", "POST"])
def edit_post(post_id):
    post = _get_post(post_id)
    if post["status"] != "draft":
        abort(409, description="Seuls les brouillons peuvent être modifiés dans cette version.")
    values = {"title": post["title"], "content": post["content"], "platform": post["platform"]}
    errors = {}
    if request.method == "POST":
        values, errors = _validated_form()
        if not errors:
            get_db().execute(
                "UPDATE posts SET title = ?, content = ?, platform = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
                (values["title"], values["content"], values["platform"], _now(), post_id),
            )
            get_db().commit()
            flash("Brouillon modifié.", "success")
            return redirect(url_for("posts.detail", post_id=post_id))
    return render_template("posts/form.html", values=values, errors=errors, platforms=PLATFORMS, page_title="Modifier le brouillon"), 400 if errors else 200


@posts_bp.post("/<int:post_id>/delete")
def delete_post(post_id):
    post = _get_post(post_id)
    if post["status"] != "draft":
        abort(409, description="Seuls les brouillons peuvent être supprimés dans cette version.")
    get_db().execute("DELETE FROM posts WHERE id = ? AND status = 'draft'", (post_id,))
    get_db().commit()
    flash("Brouillon supprimé.", "success")
    return redirect(url_for("posts.list_posts"))

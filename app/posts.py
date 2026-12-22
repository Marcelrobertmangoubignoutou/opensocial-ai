"""Draft post routes and input validation."""

from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from app.db import get_db
from app.media import MediaValidationError, get_media_items, remove_stored_files, save_uploads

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


def _selected_media(upload_count):
    errors = {}
    selected = []
    raw_ids = request.form.getlist("media_ids")
    try:
        selected = [int(raw_id) for raw_id in raw_ids]
    except (TypeError, ValueError):
        errors["media"] = "La sélection multimédia est invalide."
        selected = []
    if len(selected) != len(set(selected)):
        errors["media"] = "Un média ne peut être sélectionné qu’une fois."
    if len(selected) + upload_count > current_app.config["MEDIA_MAX_PER_POST"]:
        errors["media"] = "Cinq médias maximum peuvent être associés à une publication."
    if selected:
        found = {
            media_id
            for media_id in selected
            if get_db().execute("SELECT id FROM media WHERE id = ?", (media_id,)).fetchone()
        }
        if len(found) != len(set(selected)):
            errors["media"] = "Un média sélectionné n’existe plus dans la bibliothèque."
    return selected, errors


def _form_media(post_id=None):
    selected = []
    if post_id is not None:
        selected = [row["media_id"] for row in get_db().execute("SELECT media_id FROM post_media WHERE post_id = ?", (post_id,)).fetchall()]
    return get_media_items(), selected


def _insert_post_media(connection, post_id, media_ids):
    for position, media_id in enumerate(media_ids):
        connection.execute(
            "INSERT INTO post_media (post_id, media_id, position) VALUES (?, ?, ?)",
            (post_id, media_id, position),
        )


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
    media_items, selected_media_ids = _form_media()
    if request.method == "POST":
        values, errors = _validated_form()
        uploads = [item for item in request.files.getlist("media_files") if item and item.filename]
        selected_media_ids, media_errors = _selected_media(len(uploads))
        errors.update(media_errors)
        if not errors:
            connection = get_db()
            stored_names = []
            try:
                with connection:
                    uploaded_ids, stored_names = save_uploads(connection, uploads)
                    now = _now()
                    cursor = connection.execute(
                        "INSERT INTO posts (title, content, platform, status, created_at, updated_at) VALUES (?, ?, ?, 'draft', ?, ?)",
                        (values["title"], values["content"], values["platform"], now, now),
                    )
                    _insert_post_media(connection, cursor.lastrowid, selected_media_ids + uploaded_ids)
            except MediaValidationError as error:
                errors["media"] = str(error)
                remove_stored_files(stored_names)
            except Exception:
                remove_stored_files(stored_names)
                raise
            else:
                flash("Brouillon enregistré.", "success")
                return redirect(url_for("posts.detail", post_id=cursor.lastrowid))
    return render_template("posts/form.html", values=values, errors=errors, platforms=PLATFORMS, page_title="Créer un brouillon", media_items=media_items, selected_media_ids=selected_media_ids), 400 if errors else 200


@posts_bp.get("/<int:post_id>")
def detail(post_id):
    post = _get_post(post_id)
    media_items = get_db().execute(
        "SELECT m.* FROM media AS m JOIN post_media AS pm ON pm.media_id = m.id WHERE pm.post_id = ? ORDER BY pm.position, m.id",
        (post_id,),
    ).fetchall()
    return render_template("posts/detail.html", post=post, platforms=PLATFORMS, statuses=STATUSES, media_items=media_items)


@posts_bp.route("/<int:post_id>/edit", methods=["GET", "POST"])
def edit_post(post_id):
    post = _get_post(post_id)
    if post["status"] != "draft":
        abort(409, description="Seuls les brouillons peuvent être modifiés dans cette version.")
    values = {"title": post["title"], "content": post["content"], "platform": post["platform"]}
    errors = {}
    media_items, selected_media_ids = _form_media(post_id)
    if request.method == "POST":
        values, errors = _validated_form()
        uploads = [item for item in request.files.getlist("media_files") if item and item.filename]
        selected_media_ids, media_errors = _selected_media(len(uploads))
        errors.update(media_errors)
        if not errors:
            connection = get_db()
            stored_names = []
            try:
                with connection:
                    uploaded_ids, stored_names = save_uploads(connection, uploads)
                    connection.execute(
                        "UPDATE posts SET title = ?, content = ?, platform = ?, updated_at = ? WHERE id = ? AND status = 'draft'",
                        (values["title"], values["content"], values["platform"], _now(), post_id),
                    )
                    connection.execute("DELETE FROM post_media WHERE post_id = ?", (post_id,))
                    _insert_post_media(connection, post_id, selected_media_ids + uploaded_ids)
            except MediaValidationError as error:
                errors["media"] = str(error)
                remove_stored_files(stored_names)
            except Exception:
                remove_stored_files(stored_names)
                raise
            else:
                flash("Brouillon modifié.", "success")
                return redirect(url_for("posts.detail", post_id=post_id))
    return render_template("posts/form.html", values=values, errors=errors, platforms=PLATFORMS, page_title="Modifier le brouillon", media_items=media_items, selected_media_ids=selected_media_ids), 400 if errors else 200


@posts_bp.post("/<int:post_id>/delete")
def delete_post(post_id):
    post = _get_post(post_id)
    if post["status"] != "draft":
        abort(409, description="Seuls les brouillons peuvent être supprimés dans cette version.")
    get_db().execute("DELETE FROM posts WHERE id = ? AND status = 'draft'", (post_id,))
    get_db().commit()
    flash("Brouillon supprimé.", "success")
    return redirect(url_for("posts.list_posts"))


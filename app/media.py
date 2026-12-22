"""Private media storage, validation and library routes."""

import hashlib
import os
import re
import uuid
import warnings
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, session, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename

from app.db import get_db

media_bp = Blueprint("media", __name__, url_prefix="/media")
studio_bp = Blueprint("studio", __name__, url_prefix="/studio")


class MediaValidationError(ValueError):
    """A user upload failed a safe-media check."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _classify(header):
    if header.startswith(b"\xff\xd8\xff"):
        return "image", "image/jpeg", "JPEG", {".jpg", ".jpeg"}
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", "image/png", "PNG", {".png"}
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image", "image/webp", "WEBP", {".webp"}
    if len(header) >= 16 and int.from_bytes(header[:4], "big") >= 16 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand == b"qt  ":
            return "video", "video/quicktime", None, {".mov"}
        if brand in {b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"MSNV"}:
            return "video", "video/mp4", None, {".mp4"}
        raise MediaValidationError("Le conteneur vidéo MP4 ou MOV n’est pas reconnu.")
    if header.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in header.lower():
        return "video", "video/webm", None, {".webm"}
    raise MediaValidationError("Format non pris en charge. Utilisez JPG, PNG, WebP, MP4, MOV ou WebM.")


def _storage_dir():
    directory = os.path.realpath(current_app.config["MEDIA_STORAGE_DIR"])
    os.makedirs(directory, mode=0o700, exist_ok=True)
    return directory


def media_path(stored_name):
    if not re.fullmatch(r"[0-9a-f]{32}\.(?:jpg|jpeg|png|webp|mp4|mov|webm)", stored_name or ""):
        abort(404)
    root = _storage_dir()
    path = os.path.realpath(os.path.join(root, stored_name))
    if os.path.commonpath([root, path]) != root:
        abort(404)
    return path


def remove_stored_files(stored_names):
    for stored_name in stored_names:
        try:
            os.remove(media_path(stored_name))
        except FileNotFoundError:
            pass


def _write_and_validate(upload):
    name = secure_filename(upload.filename or "")
    if not name or len(name) > 180:
        raise MediaValidationError("Le nom du fichier est vide ou trop long.")
    extension = os.path.splitext(name)[1].lower()
    header = upload.stream.read(4096)
    upload.stream.seek(0)
    media_type, mime_type, image_format, allowed_extensions = _classify(header)
    if extension not in allowed_extensions:
        raise MediaValidationError("L’extension ne correspond pas au contenu réel du fichier.")
    maximum = current_app.config["MEDIA_MAX_IMAGE_BYTES" if media_type == "image" else "MEDIA_MAX_VIDEO_BYTES"]
    directory = _storage_dir()
    temporary_name = f"{uuid.uuid4().hex}.part"
    temporary_path = os.path.join(directory, temporary_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with open(temporary_path, "xb") as output:
            while True:
                chunk = upload.stream.read(64 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > maximum:
                    raise MediaValidationError("Le fichier dépasse la taille autorisée pour ce type de média.")
                digest.update(chunk)
                output.write(chunk)
        if size == 0:
            raise MediaValidationError("Le fichier est vide.")

        if media_type == "image":
            _sanitize_image(temporary_path, image_format)
            size = os.path.getsize(temporary_path)
            if size > maximum:
                raise MediaValidationError("L’image traitée dépasse la taille autorisée.")
            with open(temporary_path, "rb") as image_file:
                digest = hashlib.sha256(image_file.read())

        stored_name = f"{uuid.uuid4().hex}{extension}"
        final_path = media_path(stored_name)
        os.replace(temporary_path, final_path)
        return {
            "original_name": name,
            "stored_name": stored_name,
            "media_type": media_type,
            "mime_type": mime_type,
            "size_bytes": size,
            "sha256": digest.hexdigest(),
        }
    except Exception:
        try:
            os.remove(temporary_path)
        except FileNotFoundError:
            pass
        raise


def _sanitize_image(path, expected_format):
    sanitized_path = f"{path}.clean"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                if image.format != expected_format:
                    raise MediaValidationError("Le contenu image ne correspond pas à son format détecté.")
                if image.width * image.height > current_app.config["MEDIA_MAX_IMAGE_PIXELS"]:
                    raise MediaValidationError("Les dimensions de l’image dépassent la limite autorisée.")
                image.verify()
            with Image.open(path) as image:
                cleaned = ImageOps.exif_transpose(image)
                if expected_format == "JPEG" and cleaned.mode not in ("RGB", "L"):
                    cleaned = cleaned.convert("RGB")
                save_options = {"optimize": True}
                if expected_format == "JPEG":
                    save_options["quality"] = 90
                elif expected_format == "WEBP":
                    save_options["quality"] = 90
                cleaned.save(sanitized_path, format=expected_format, **save_options)
        os.replace(sanitized_path, path)
    except MediaValidationError:
        raise
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise MediaValidationError("Le fichier image est invalide ou ne peut pas être traité.") from error
    finally:
        try:
            os.remove(sanitized_path)
        except FileNotFoundError:
            pass


def save_uploads(connection, uploads, owner_id):
    media_ids = []
    stored_names = []
    try:
        for upload in uploads:
            if not upload or not upload.filename:
                continue
            details = _write_and_validate(upload)
            stored_names.append(details["stored_name"])
            cursor = connection.execute(
                "INSERT INTO media (owner_id, original_name, stored_name, media_type, mime_type, size_bytes, sha256, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (owner_id, details["original_name"], details["stored_name"], details["media_type"], details["mime_type"], details["size_bytes"], details["sha256"], _now()),
            )
            media_ids.append(cursor.lastrowid)
        return media_ids, stored_names
    except Exception:
        remove_stored_files(stored_names)
        raise


def get_media_items():
    return get_db().execute(
        "SELECT m.*, COUNT(pm.post_id) AS post_count FROM media AS m LEFT JOIN post_media AS pm ON pm.media_id = m.id WHERE m.owner_id = ? GROUP BY m.id ORDER BY m.created_at DESC, m.id DESC",
        (session["user_id"],),
    ).fetchall()


@media_bp.get("")
def library():
    return render_template("media/library.html", media_items=get_media_items())


@media_bp.post("/upload")
def upload():
    uploads = [item for item in request.files.getlist("media_files") if item and item.filename]
    if not uploads:
        flash("Choisissez au moins un fichier à importer.", "error")
        return redirect(url_for("media.library"))
    if len(uploads) > current_app.config["MEDIA_MAX_PER_POST"]:
        flash("Vous pouvez importer cinq fichiers au maximum à la fois.", "error")
        return redirect(url_for("media.library"))
    try:
        connection = get_db()
        with connection:
            media_ids, _stored = save_uploads(connection, uploads, session["user_id"])
    except MediaValidationError as error:
        flash(str(error), "error")
        return redirect(url_for("media.library"))
    flash(f"{len(media_ids)} média(s) importé(s).", "success")
    return redirect(url_for("media.library"))


@media_bp.get("/<int:media_id>/file")
def file(media_id):
    item = get_db().execute("SELECT stored_name, mime_type FROM media WHERE id = ? AND owner_id = ?", (media_id, session["user_id"])).fetchone()
    if item is None:
        abort(404)
    path = media_path(item["stored_name"])
    if not os.path.isfile(path):
        abort(404)
    response = send_file(path, mimetype=item["mime_type"], as_attachment=False, conditional=True)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@media_bp.post("/<int:media_id>/delete")
def delete(media_id):
    connection = get_db()
    item = connection.execute("SELECT stored_name FROM media WHERE id = ? AND owner_id = ?", (media_id, session["user_id"])).fetchone()
    if item is None:
        abort(404)
    with connection:
        connection.execute("DELETE FROM media WHERE id = ?", (media_id,))
    remove_stored_files([item["stored_name"]])
    flash("Média supprimé. Il a aussi été retiré des brouillons associés.", "success")
    return redirect(url_for("media.library"))


@studio_bp.get("")
def studio():
    return render_template("studio.html", result=None, ai_configured=bool(os.environ.get("OPENAI_API_KEY")))


@studio_bp.post("/generate-text")
def generate_text():
    """Call OpenAI only after the signed-in user confirms this may incur a charge."""
    import json
    import urllib.error
    import urllib.request

    prompt = request.form.get("prompt", "").strip()
    mode = request.form.get("mode", "post")
    model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        flash("Génération indisponible : configurez OPENAI_API_KEY dans l’environnement du serveur.", "error")
        return render_template("studio.html", result=None, ai_configured=False), 503
    if not request.form.get("confirm_cost"):
        flash("Confirmez que vous autorisez cet appel au fournisseur, qui peut être facturé.", "error")
        return render_template("studio.html", result=None, ai_configured=True), 400
    if not prompt or len(prompt) > 4000:
        flash("Saisissez une consigne de 1 à 4 000 caractères.", "error")
        return render_template("studio.html", result=None, ai_configured=True), 400
    instructions = {
        "post": "Écris une publication sociale claire, vivante et prête à être relue. Réponds uniquement avec le texte.",
        "ideas": "Propose cinq idées de publications distinctes et concrètes. Réponds en français avec une liste numérotée.",
        "script": "Écris un script vidéo court avec une accroche, des indications de scène et une conclusion. Réponds en français.",
        "adapt": "Adapte le texte fourni pour Bluesky, Instagram, LinkedIn et X avec une version clairement étiquetée pour chaque réseau. Ne prétends pas qu'une connexion à ces services existe.",
    }
    payload = json.dumps({"model": model, "instructions": instructions.get(mode, instructions["post"]), "input": prompt, "max_output_tokens": 700}).encode("utf-8")
    req = urllib.request.Request("https://api.openai.com/v1/responses", data=payload, headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.load(response)
        result = data.get("output_text")
        if not result:
            result = "\n".join(block.get("text", "") for item in data.get("output", []) for block in item.get("content", []) if block.get("type") == "output_text")
        if not result:
            raise ValueError("Le fournisseur n’a pas renvoyé de texte exploitable.")
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as error:
        current_app.logger.warning("AI text generation failed: %s", type(error).__name__)
        flash("Le fournisseur n’a pas pu terminer la génération. Vérifiez sa configuration et réessayez.", "error")
        return render_template("studio.html", result=None, ai_configured=True), 502
    return render_template("studio.html", result=result, ai_configured=True)

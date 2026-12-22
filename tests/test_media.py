import io
import re
import sqlite3
from pathlib import Path

from PIL import Image

from app import create_app


def _client(tmp_path, **config):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "media-test-secret",
        "DATABASE": str(tmp_path / "media-test.sqlite3"),
        "MEDIA_STORAGE_DIR": str(tmp_path / "private-media"),
        **config,
    })
    client = app.test_client()
    token = _token(client, "/auth/register")
    client.post("/auth/register", data={"_csrf_token": token, "email": "media@example.com", "password": "media-test-password"})
    return app, client


def _token(client, path="/media"):
    response = client.get(path)
    match = re.search(rb'name="_csrf_token" value="([^"]+)"', response.data)
    assert match is not None
    return match.group(1).decode()


def _png_bytes():
    stream = io.BytesIO()
    Image.new("RGB", (8, 8), color=(30, 80, 140)).save(stream, format="PNG")
    return stream.getvalue()


def _video_bytes():
    # A bounded ISO Base Media File Format header is enough to test container sniffing.
    return b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 24


def _upload(client, filename, content):
    return client.post("/media/upload", data={
        "_csrf_token": _token(client),
        "media_files": (io.BytesIO(content), filename),
    }, content_type="multipart/form-data", follow_redirects=True)


def test_photo_upload_is_sanitized_stored_and_retrievable(tmp_path):
    app, client = _client(tmp_path)
    response = _upload(client, "photo.png", _png_bytes())
    assert response.status_code == 200
    assert "photo.png" in response.get_data(as_text=True)

    with sqlite3.connect(app.config["DATABASE"]) as connection:
        media_id, stored_name, media_type, mime_type = connection.execute(
            "SELECT id, stored_name, media_type, mime_type FROM media"
        ).fetchone()
    assert media_type == "image"
    assert mime_type == "image/png"
    assert stored_name != "photo.png"
    file_response = client.get(f"/media/{media_id}/file")
    assert file_response.status_code == 200
    assert file_response.mimetype == "image/png"
    assert file_response.headers["X-Content-Type-Options"] == "nosniff"
    assert file_response.data.startswith(b"\x89PNG\r\n\x1a\n")


def test_video_upload_is_classified_and_retrievable(tmp_path):
    app, client = _client(tmp_path)
    response = _upload(client, "clip.mp4", _video_bytes())
    assert response.status_code == 200
    assert "clip.mp4" in response.get_data(as_text=True)

    with sqlite3.connect(app.config["DATABASE"]) as connection:
        media_id, media_type, mime_type = connection.execute(
            "SELECT id, media_type, mime_type FROM media"
        ).fetchone()
    assert (media_type, mime_type) == ("video", "video/mp4")
    file_response = client.get(f"/media/{media_id}/file")
    assert file_response.status_code == 200
    assert file_response.mimetype == "video/mp4"
    assert file_response.data == _video_bytes()


def test_dangerous_or_mismatched_file_is_rejected(tmp_path):
    app, client = _client(tmp_path)
    response = _upload(client, "payload.jpg", b"<script>alert('x')</script>")

    assert response.status_code == 200
    assert "Format non pris en charge" in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0


def test_file_with_wrong_extension_is_rejected(tmp_path):
    app, client = _client(tmp_path)
    response = _upload(client, "video.png", _video_bytes())

    assert "L’extension ne correspond pas" in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0


def test_image_size_limit_is_enforced(tmp_path):
    app, client = _client(tmp_path, MEDIA_MAX_IMAGE_BYTES=32)
    response = _upload(client, "photo.png", _png_bytes())

    assert "dépasse la taille autorisée" in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0


def test_media_association_survives_app_restart(tmp_path):
    app, client = _client(tmp_path)
    _upload(client, "photo.png", _png_bytes())
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        media_id = connection.execute("SELECT id FROM media").fetchone()[0]

    response = client.post("/posts/new", data={
        "_csrf_token": _token(client, "/posts/new"),
        "title": "Publication avec image",
        "content": "Texte avec un média conservé.",
        "platform": "facebook",
        "media_ids": str(media_id),
    }, follow_redirects=True)
    assert "photo.png" in response.get_data(as_text=True)

    restarted_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "media-test-secret",
        "DATABASE": app.config["DATABASE"],
        "MEDIA_STORAGE_DIR": app.config["MEDIA_STORAGE_DIR"],
    })
    restarted_client = restarted_app.test_client()
    token = _token(restarted_client, "/auth/login")
    restarted_client.post("/auth/login", data={"_csrf_token": token, "email": "media@example.com", "password": "media-test-password"})
    detail = restarted_client.get("/posts/1")
    assert detail.status_code == 200
    assert "photo.png" in detail.get_data(as_text=True)
    assert restarted_client.get(f"/media/{media_id}/file").status_code == 200


def test_post_form_uploads_and_attaches_new_media(tmp_path):
    app, client = _client(tmp_path)
    response = client.post("/posts/new", data={
        "_csrf_token": _token(client, "/posts/new"),
        "title": "Publication et photo",
        "content": "Texte et média importés ensemble.",
        "platform": "facebook",
        "media_files": (io.BytesIO(_png_bytes()), "attached.png"),
    }, content_type="multipart/form-data", follow_redirects=True)

    assert response.status_code == 200
    assert "attached.png" in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        post_id, media_id = connection.execute("SELECT post_id, media_id FROM post_media").fetchone()
        stored_name = connection.execute("SELECT stored_name FROM media WHERE id = ?", (media_id,)).fetchone()[0]
    assert post_id == 1
    assert (Path(app.config["MEDIA_STORAGE_DIR"]) / stored_name).is_file()


def test_deleting_media_removes_file_and_post_association(tmp_path):
    app, client = _client(tmp_path)
    _upload(client, "photo.png", _png_bytes())
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        media_id = connection.execute("SELECT id FROM media").fetchone()[0]

    client.post("/posts/new", data={
        "_csrf_token": _token(client, "/posts/new"),
        "title": "Publication à nettoyer",
        "content": "Texte",
        "platform": "x",
        "media_ids": str(media_id),
    })
    response = client.post(f"/media/{media_id}/delete", data={"_csrf_token": _token(client)})

    assert response.status_code == 302
    assert client.get(f"/media/{media_id}/file").status_code == 404
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM post_media").fetchone()[0] == 0


def test_ai_studio_discloses_missing_provider_without_generation(tmp_path):
    _app, client = _client(tmp_path)
    response = client.get("/studio")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "OPENAI_API_KEY" in body
    assert "Générer avec l’IA" in body
    assert "Images et vidéos IA" in body

import re
import sqlite3

import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret-key",
        "DATABASE": str(tmp_path / "test.sqlite3"),
    })


@pytest.fixture
def client(app):
    return app.test_client()


def form_token(client, path="/posts/new"):
    response = client.get(path)
    match = re.search(rb'name="_csrf_token" value="([^"]+)"', response.data)
    assert match is not None
    return match.group(1).decode()


def create_draft(client, **overrides):
    data = {
        "_csrf_token": form_token(client),
        "title": "Publication de test",
        "content": "Un texte préparé localement.",
        "platform": "bluesky",
    }
    data.update(overrides)
    return client.post("/posts/new", data=data, follow_redirects=True)


def test_homepage_and_publication_navigation(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "OpenSocial AI" in response.get_data(as_text=True)
    assert "/posts" in response.get_data(as_text=True)


def test_workspace_pages_disclose_missing_integrations_and_empty_real_state(client):
    accounts = client.get("/accounts")
    calendar = client.get("/calendar")
    history = client.get("/history")

    assert accounts.status_code == 200
    assert "Aucun compte n’est connecté" in accounts.get_data(as_text=True)
    assert "Connecteur non intégré" in accounts.get_data(as_text=True)
    assert calendar.status_code == 200
    assert "Aucune tâche planifiée" in calendar.get_data(as_text=True)
    assert history.status_code == 200
    assert "Aucune tentative enregistrée" in history.get_data(as_text=True)


def test_post_editor_discloses_single_network_and_non_platform_mock_preview(client):
    response = client.get("/posts/new")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Un seul réseau peut être sélectionné" in body
    assert "Il ne reproduit pas le rendu final d’une plateforme." in body


def test_create_draft_persists_to_sqlite_and_preview_escapes_html(app, client):
    response = create_draft(client, title="<script>alert(1)</script>")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
    assert "Brouillon" in body
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        row = connection.execute("SELECT title, platform, status, created_at, updated_at FROM posts").fetchone()
    assert row[:3] == ("<script>alert(1)</script>", "bluesky", "draft")
    assert row[3] and row[4] >= row[3]


def test_edit_draft_updates_content(client):
    create_draft(client)
    token = form_token(client, "/posts/1/edit")

    response = client.post("/posts/1/edit", data={
        "_csrf_token": token,
        "title": "Titre modifié",
        "content": "Texte mis à jour.",
        "platform": "x",
    }, follow_redirects=True)

    assert response.status_code == 200
    assert "Titre modifié" in response.get_data(as_text=True)
    assert "Texte mis à jour." in response.get_data(as_text=True)
    assert "X" in response.get_data(as_text=True)


def test_delete_draft_requires_csrf_and_removes_record(client, app):
    create_draft(client)
    assert client.post("/posts/1/delete").status_code == 400

    response = client.post("/posts/1/delete", data={"_csrf_token": form_token(client, "/posts/1")}, follow_redirects=True)

    assert response.status_code == 200
    assert "Brouillon supprimé." in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0


def test_invalid_input_is_rejected_without_saving(client, app):
    response = client.post("/posts/new", data={
        "_csrf_token": form_token(client),
        "title": "Titre",
        "content": "Texte",
        "platform": "unknown-network",
    })

    assert response.status_code == 400
    assert "Choisissez un réseau social proposé." in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0


@pytest.mark.parametrize("field,value", [
    ("title", ""),
    ("title", "x" * 121),
    ("content", ""),
    ("content", "x" * 10001),
])
def test_required_fields_and_size_limits_are_enforced(client, app, field, value):
    response = client.post("/posts/new", data={
        "_csrf_token": form_token(client),
        "title": "Titre valide",
        "content": "Texte valide",
        "platform": "facebook",
        field: value,
    })

    assert response.status_code == 400
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0


def test_app_uses_random_secret_when_environment_is_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENSOCIAL_SECRET_KEY", raising=False)
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "secret-test.sqlite3")})

    assert len(app.config["SECRET_KEY"]) >= 64
    assert app.debug is False

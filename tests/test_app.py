import re
import sqlite3
from datetime import datetime, timedelta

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
    client = app.test_client()
    token = form_token(client, "/auth/register")
    client.post("/auth/register", data={"_csrf_token": token, "email": "test@example.com", "password": "test-password-123"})
    return client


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


def test_ai_studio_refuses_generation_without_provider_configuration(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    token = form_token(client, "/studio")
    response = client.post("/studio/generate-text", data={"_csrf_token": token, "prompt": "Écris une publication", "confirm_cost": "yes"})
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.get_data(as_text=True)


def test_ai_studio_requires_explicit_cost_confirmation(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    token = form_token(client, "/studio")
    response = client.post("/studio/generate-text", data={"_csrf_token": token, "prompt": "Écris une publication"})
    assert response.status_code == 400
    assert "Confirmez" in response.get_data(as_text=True)


def test_platform_variants_are_saved_with_the_post(client, app):
    create_draft(client, variant_bluesky="Version courte pour Bluesky", variant_linkedin="Version détaillée pour LinkedIn")
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        rows = connection.execute("SELECT platform, content FROM post_variants ORDER BY platform").fetchall()
    assert rows == [("bluesky", "Version courte pour Bluesky"), ("linkedin", "Version détaillée pour LinkedIn")]


def test_private_pages_redirect_to_login_and_passwords_are_hashed(app):
    client = app.test_client()
    assert client.get("/").status_code == 302
    assert client.get("/posts").headers["Location"].endswith("/auth/login")
    token = form_token(client, "/auth/register")
    response = client.post("/auth/register", data={
        "_csrf_token": token, "email": "person@example.com", "password": "a-long-test-password"
    })
    assert response.status_code == 302
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        password_hash = connection.execute("SELECT password_hash FROM users WHERE email = ?", ("person@example.com",)).fetchone()[0]
    assert password_hash != "a-long-test-password"
    assert password_hash.startswith("scrypt:")


def test_registration_rejects_short_password(app):
    client = app.test_client()
    token = form_token(client, "/auth/register")
    response = client.post("/auth/register", data={"_csrf_token": token, "email": "person@example.com", "password": "short"})
    assert response.status_code == 400
    assert client.get("/auth/login").status_code == 200


def test_workspace_pages_disclose_missing_integrations_and_empty_real_state(client):
    accounts = client.get("/accounts")
    calendar = client.get("/calendar")
    history = client.get("/history")

    assert accounts.status_code == 200
    assert "Aucun compte autorisé" in accounts.get_data(as_text=True)
    assert "Continuer avec Bluesky" in accounts.get_data(as_text=True)
    assert "À intégrer" in accounts.get_data(as_text=True)
    assert calendar.status_code == 200
    assert "Aucune tâche planifiée" in calendar.get_data(as_text=True)
    assert history.status_code == 200
    assert "Aucune tentative enregistrée" in history.get_data(as_text=True)


def test_post_editor_discloses_platform_and_live_preview(client):
    response = client.get("/posts/new")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Version principale" in body
    assert "Préparer les variantes par réseau" in body
    assert "Le rendu final dépend de la plateforme." in body


def test_accounts_and_publication_data_are_isolated_per_user(app, client):
    create_draft(client)
    other = app.test_client()
    token = form_token(other, "/auth/register")
    other.post("/auth/register", data={"_csrf_token": token, "email": "second@example.com", "password": "second-test-password"})
    assert other.get("/posts/1").status_code == 404
    assert "Publication de test" not in other.get("/posts").get_data(as_text=True)


def test_scheduling_creates_a_durable_real_target_for_an_authorized_account(app, client):
    with app.app_context():
        from app.db import get_db
        db = get_db()
        db.execute(
            "INSERT INTO social_accounts (owner_id, platform, platform_account_id, account_label, status, created_at, updated_at) VALUES (1, 'bluesky', 'did:plc:test', 'test.bsky.social', 'connected', 'now', 'now')"
        )
        db.commit()
        account_id = db.execute("SELECT id FROM social_accounts WHERE platform_account_id = 'did:plc:test'").fetchone()[0]
    scheduled_at = (datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0).isoformat()
    response = client.post("/posts/new", data={
        "_csrf_token": form_token(client), "title": "Envoi planifié", "content": "Message de test",
        "platform": "bluesky", "intent": "schedule", "account_ids": str(account_id), "scheduled_at": scheduled_at,
    })
    assert response.status_code == 302
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        post_status, target_status, job_status = connection.execute(
            "SELECT p.status, t.status, j.status FROM posts p JOIN publication_targets t ON t.post_id = p.id JOIN publication_jobs j ON j.target_id = t.id"
        ).fetchone()
    assert (post_status, target_status, job_status) == ("scheduled", "scheduled", "queued")


def test_scheduling_refuses_an_account_owned_by_another_user(app, client):
    other = app.test_client()
    token = form_token(other, "/auth/register")
    other.post("/auth/register", data={"_csrf_token": token, "email": "owner@example.com", "password": "owner-test-password"})
    with app.app_context():
        from app.db import get_db
        db = get_db()
        db.execute("INSERT INTO social_accounts (owner_id, platform, platform_account_id, account_label, status, created_at, updated_at) VALUES (2, 'bluesky', 'did:plc:other', 'other.bsky.social', 'connected', 'now', 'now')")
        db.commit()
        account_id = db.execute("SELECT id FROM social_accounts WHERE platform_account_id = 'did:plc:other'").fetchone()[0]
    response = client.post("/posts/new", data={
        "_csrf_token": form_token(client), "title": "Refus", "content": "Message",
        "platform": "bluesky", "intent": "publish_now", "account_ids": str(account_id),
    })
    assert response.status_code == 400
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0


def test_bluesky_oauth_fails_closed_when_token_encryption_key_is_missing(monkeypatch, client, app):
    monkeypatch.delenv("OPENSOCIAL_TOKEN_ENCRYPTION_KEY", raising=False)
    response = client.post("/accounts/bluesky/connect", data={
        "_csrf_token": form_token(client, "/accounts"), "handle": "example.bsky.social"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert "clé de chiffrement" in response.get_data(as_text=True)
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM connection_flows").fetchone()[0] == 0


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

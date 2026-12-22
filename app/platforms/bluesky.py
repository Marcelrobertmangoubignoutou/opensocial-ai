"""Bluesky OAuth connection and confirmed text publication."""

import json
import os
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from app.db import get_db
from app.platforms.base import PublishResult

PLATFORM = "bluesky"
SCOPE = "atproto repo:app.bsky.feed.post?action=create"


class IndeterminatePublicationError(RuntimeError):
    """The provider may have accepted the post, so automatic retry is unsafe."""


def _fernet():
    key = os.environ.get("OPENSOCIAL_TOKEN_ENCRYPTION_KEY", "").strip()
    if not key:
        raise RuntimeError("La clé de chiffrement des connexions n’est pas configurée.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as error:
        raise RuntimeError("La clé de chiffrement des connexions est invalide.") from error


def generate_encryption_key():
    return Fernet.generate_key().decode("ascii")


class DatabaseSessionStore:
    """Persist opaque OAuth session state encrypted under a deployment key."""

    def __init__(self, owner_id=None, pending=False):
        self.owner_id = owner_id
        self.pending = pending

    def get(self, did):
        from atproto import OAuthSessionData

        query = "SELECT token_ciphertext FROM social_accounts WHERE platform = ? AND platform_account_id = ?"
        params = [PLATFORM, did]
        if self.owner_id is not None:
            query += " AND owner_id = ?"
            params.append(self.owner_id)
        query += " AND token_ciphertext IS NOT NULL ORDER BY id LIMIT 1"
        row = get_db().execute(query, params).fetchone()
        if row is None:
            return None
        try:
            clear = _fernet().decrypt(bytes(row["token_ciphertext"]))
            return OAuthSessionData.from_dict(json.loads(clear))
        except (InvalidToken, ValueError, TypeError, json.JSONDecodeError) as error:
            raise RuntimeError("La session OAuth stockée ne peut pas être déchiffrée.") from error

    def set(self, did, session_data):
        encrypted = _fernet().encrypt(json.dumps(session_data.to_dict(), separators=(",", ":")).encode())
        owner_id = self.owner_id
        if owner_id is None:
            existing = get_db().execute(
                "SELECT owner_id FROM social_accounts WHERE platform = ? AND platform_account_id = ? ORDER BY id LIMIT 1",
                (PLATFORM, did),
            ).fetchone()
            if existing is None:
                raise RuntimeError("Aucun propriétaire ne correspond à cette session sociale.")
            owner_id = existing["owner_id"]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        get_db().execute(
            "INSERT INTO social_accounts (owner_id, platform, platform_account_id, account_label, status, token_ciphertext, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(owner_id, platform, platform_account_id) DO UPDATE SET "
            "token_ciphertext = excluded.token_ciphertext, status = CASE WHEN social_accounts.status = 'connected' THEN 'connected' ELSE excluded.status END, updated_at = excluded.updated_at",
            (owner_id, PLATFORM, did, did, "pending" if self.pending else "connected", encrypted, now, now),
        )
        get_db().commit()

    def delete(self, did):
        query = "UPDATE social_accounts SET status = 'revoked', token_ciphertext = NULL, updated_at = ? WHERE platform = ? AND platform_account_id = ?"
        params = [datetime.now(timezone.utc).isoformat(timespec="seconds"), PLATFORM, did]
        if self.owner_id is not None:
            query += " AND owner_id = ?"
            params.append(self.owner_id)
        get_db().execute(query, params)
        get_db().commit()


class BlueskyConnector:
    platform = PLATFORM

    def publish(self, *, account, content, idempotency_key):
        del idempotency_key  # Bluesky does not expose an idempotent post endpoint.
        from atproto import Client, OAuthClient

        store = DatabaseSessionStore(owner_id=account["owner_id"])
        oauth = OAuthClient.loopback(scope=SCOPE, session_store=store)
        session = oauth.restore(account["platform_account_id"])
        if not session.permissions.allows_repo(collection="app.bsky.feed.post", action="create"):
            raise RuntimeError("L’autorisation Bluesky ne permet pas de créer des publications.")
        client = Client()
        client.login_oauth(session)
        try:
            post = client.send_post(content)
        except Exception as error:
            raise IndeterminatePublicationError("La réponse réseau ne permet pas de savoir si Bluesky a accepté la publication; aucune reprise automatique ne sera tentée.") from error
        uri = getattr(post, "uri", None)
        if not uri or not isinstance(uri, str) or not uri.startswith("at://"):
            raise IndeterminatePublicationError("Bluesky n’a pas renvoyé d’URI de publication vérifiable.")
        pieces = uri.split("/")
        if len(pieces) < 5:
            raise IndeterminatePublicationError("Bluesky a renvoyé un identifiant de publication incomplet.")
        permalink = f"https://bsky.app/profile/{pieces[2]}/post/{pieces[-1]}"
        return PublishResult(remote_post_id=uri, permalink=permalink)

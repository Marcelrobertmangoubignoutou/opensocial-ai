"""User-authorized social account connection routes."""

import threading
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for

from app.db import get_db
from app.platforms.bluesky import DatabaseSessionStore, SCOPE, _fernet

social_bp = Blueprint("social", __name__)


def _flow_update(flow_id, **values):
    assignments = ", ".join(f"{column} = ?" for column in values)
    get_db().execute(f"UPDATE connection_flows SET {assignments} WHERE id = ?", (*values.values(), flow_id))
    get_db().commit()


def _authorize_bluesky(app, flow_id, owner_id, handle):
    with app.app_context():
        try:
            from atproto import OAuthClient, models

            def publish_auth_url(address):
                parsed = urlparse(address)
                if parsed.scheme != "https" or not parsed.netloc:
                    raise RuntimeError("Le fournisseur OAuth a renvoyé une adresse non sécurisée.")
                _flow_update(flow_id, authorization_url=address)

            oauth = OAuthClient.loopback(
                scope=SCOPE,
                session_store=DatabaseSessionStore(owner_id=owner_id, pending=True),
            )
            result = oauth.login_with_browser(handle, open_url=publish_auth_url, timeout=300)
            allowed = result.permissions.allows_repo(collection=models.ids.AppBskyFeedPost, action="create")
            if not allowed:
                result.revoke()
                raise RuntimeError("L’autorisation accordée ne permet pas de publier sur Bluesky.")
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            account = get_db().execute(
                "SELECT id FROM social_accounts WHERE owner_id = ? AND platform = 'bluesky' AND platform_account_id = ?",
                (owner_id, result.did),
            ).fetchone()
            if account is None:
                raise RuntimeError("La session OAuth n’a pas été enregistrée.")
            get_db().execute("UPDATE social_accounts SET status = 'connected', account_label = ?, updated_at = ? WHERE id = ?", (handle, now, account["id"]))
            _flow_update(flow_id, status="authorized", authorization_url=None, account_id=account["id"], error_summary=None)
        except Exception as error:
            # Do not render provider messages: they can contain untrusted details.
            _flow_update(flow_id, status="failed", authorization_url=None, error_summary=type(error).__name__)


@social_bp.post("/accounts/bluesky/connect")
def connect_bluesky():
    handle = request.form.get("handle", "").strip().lower()
    if len(handle) < 3 or len(handle) > 253 or any(character.isspace() for character in handle):
        flash("Saisissez un handle Bluesky ou un DID valide.", "error")
        return redirect(url_for("workspace.accounts"))
    try:
        _fernet()
    except RuntimeError as error:
        flash(str(error) + " Générez-la avant de démarrer OAuth.", "error")
        return redirect(url_for("workspace.accounts"))
    flow_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    get_db().execute(
        "INSERT INTO connection_flows (id, owner_id, platform, status, created_at) VALUES (?, ?, 'bluesky', 'pending', ?)",
        (flow_id, session["user_id"], now),
    )
    get_db().commit()
    app = current_app._get_current_object()
    thread = threading.Thread(target=_authorize_bluesky, args=(app, flow_id, session["user_id"], handle), daemon=True)
    thread.start()
    return redirect(url_for("social.connection_status", flow_id=flow_id))


@social_bp.get("/accounts/connect/<flow_id>")
def connection_status(flow_id):
    flow = get_db().execute("SELECT id, status FROM connection_flows WHERE id = ? AND owner_id = ?", (flow_id, session["user_id"])).fetchone()
    if flow is None:
        abort(404)
    return render_template("workspace/connection_status.html", flow_id=flow_id)


@social_bp.get("/accounts/connect/<flow_id>/state")
def connection_state(flow_id):
    flow = get_db().execute(
        "SELECT status, authorization_url, account_id, error_summary FROM connection_flows WHERE id = ? AND owner_id = ?",
        (flow_id, session["user_id"],),
    ).fetchone()
    if flow is None:
        abort(404)
    address = flow["authorization_url"]
    if address and urlparse(address).scheme != "https":
        address = None
    return jsonify(status=flow["status"], authorization_url=address, account_id=flow["account_id"])


@social_bp.post("/accounts/<int:account_id>/disconnect")
def disconnect_account(account_id):
    account = get_db().execute(
        "SELECT id, platform, platform_account_id FROM social_accounts WHERE id = ? AND owner_id = ? AND status = 'connected'",
        (account_id, session["user_id"]),
    ).fetchone()
    if account is None:
        abort(404)
    if account["platform"] == "bluesky":
        try:
            from atproto import OAuthClient
            oauth = OAuthClient.loopback(scope=SCOPE, session_store=DatabaseSessionStore(owner_id=session["user_id"]))
            oauth.restore(account["platform_account_id"]).revoke()
        except Exception:
            get_db().execute("UPDATE social_accounts SET status = 'reconnect_required', token_ciphertext = NULL, updated_at = ? WHERE id = ?", (datetime.now(timezone.utc).isoformat(timespec="seconds"), account_id))
            get_db().commit()
            flash("La révocation distante n’a pas pu être confirmée. L’autorisation locale a été supprimée; vérifiez aussi les applications autorisées sur Bluesky.", "error")
            return redirect(url_for("workspace.accounts"))
    get_db().execute("UPDATE social_accounts SET status = 'revoked', token_ciphertext = NULL, updated_at = ? WHERE id = ?", (datetime.now(timezone.utc).isoformat(timespec="seconds"), account_id))
    get_db().commit()
    flash("Compte social déconnecté et autorisation révoquée.", "success")
    return redirect(url_for("workspace.accounts"))

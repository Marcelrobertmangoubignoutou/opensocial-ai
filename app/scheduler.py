"""Durable publication queue with leases, retries, and a permanent attempt log."""

import re
from datetime import datetime, timedelta, timezone

from app.db import get_db
from app.platforms import PublishResult, get_connector

MAX_ATTEMPTS = 5
LEASE_SECONDS = 120


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("A timezone-aware date is required.")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def schedule_target(target_id: int, scheduled_at: datetime) -> int:
    """Create a durable, idempotent job for one authorized platform account."""
    timestamp = _iso(scheduled_at)
    now = _iso(datetime.now(timezone.utc))
    connection = get_db()
    target = connection.execute(
        "SELECT t.id, t.status, t.platform AS target_platform, a.platform AS account_platform, a.status AS account_status "
        "FROM publication_targets t JOIN social_accounts a ON a.id = t.account_id WHERE t.id = ?",
        (target_id,),
    ).fetchone()
    if target is None:
        raise LookupError("Publication target does not exist.")
    if target["account_platform"] != target["target_platform"]:
        raise ValueError("The selected account does not support this target platform.")
    if target["account_status"] != "connected":
        raise ValueError("The social account must be connected before scheduling.")
    if target["status"] in {"processing", "published", "cancelled"}:
        raise ValueError("This publication target cannot be scheduled in its current state.")
    key = f"opensocial-target-{target_id}"
    with con…14150 tokens truncated…4M13.1 5.2a2.8 2.8 0 0 1 0 5.4M14 12.3c1.8.2 2.8 1.5 3.2 3.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>Comptes sociaux</a>
            <a class="nav-link" href="{{ url_for('studio.studio') }}" {% if request.endpoint == 'studio.studio' %}aria-current="page"{% endif %}><svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="m10 2.7 1.7 4.4 4.4 1.7-4.4 1.7-1.7 4.4-1.7-4.4-4.4-1.7 4.4-1.7L10 2.7Z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="m15.8 13.2.7 1.7 1.7.7-1.7.7-.7 1.7-.7-1.7-1.7-.7 1.7-.7.7-1.7Z" fill="currentColor"/></svg>Studio IA</a>
          </div></div>
        </nav>
        <div class="sidebar-spacer"></div>
        <div class="connection-note"><div class="connection-head"><span class="connection-dot"></span>{% if connected_accounts %}{{ connected_accounts }} compte(s) autorisé(s){% else %}Connectez un compte social{% endif %}</div><p>Bluesky utilise une autorisation OAuth réelle. Les autres plateformes restent en attente de connecteurs.</p></div>
        {% if current_user %}<div class="account-panel"><strong>{{ current_user.email }}</strong><div class="account-actions"><a href="{{ url_for('auth.settings') }}">Paramètres</a><form method="post" action="{{ url_for('auth.logout') }}"><input type="hidden" name="_csrf_token" value="{{ csrf_token() }}"><button type="submit">Déconnexion</button></form></div></div>{% endif %}
        <div class="sidebar-foot">OpenSocial AI · espace privé</div>
      </aside>
      <section class="main-panel">
        <header class="topbar"><div class="topbar-context"><strong>OpenSocial AI</strong><span class="topbar-dot"></span><span>{% block context_label %}Espace de travail{% endblock %}</span></div><span class="local-badge"><svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.4"/><path d="M2.5 8h11M8 2c1.4 1.6 2.1 3.6 2.1 6S9.4 12.4 8 14M8 2C6.6 3.6 5.9 5.6 5.9 8s.7 4.4 2.1 6" stroke="currentColor" stroke-width="1.2"/></svg>Instance locale · espace privé</span></header>
        <main class="main-content">
          {% with messages = get_flashed_messages(with_categories=true) %}{% for category, message in messages %}<div class="flash {{ category }}" role="status">{{ message }}</div>{% endfor %}{% endwith %}
          {% block content %}{% endblock %}
          <footer>OpenSocial AI · {{ connected_accounts }} compte(s) social(aux) autorisé(s). Les publications restent en attente de confirmation réelle du fournisseur.</footer>
        </main>
      </section>
    </div>
  </body>
</html>

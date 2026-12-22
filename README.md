# OpenSocial AI

OpenSocial AI est un espace privé de création et d’organisation de publications sociales, conçu pour accueillir plusieurs réseaux. Cette version comprend une interface refondue, des comptes applicatifs, une médiathèque locale et un moteur de publication asynchrone.

![Licence MIT](https://img.shields.io/badge/licence-MIT-245f42) ![Flask](https://img.shields.io/badge/backend-Flask-222) ![Tests](https://github.com/Marcelrobertmangoubignoutou/opensocial-ai/actions/workflows/tests.yml/badge.svg)

## Fonctionnalités réellement présentes

- Inscription, connexion, changement de mot de passe et isolation des données par utilisateur.
- Création, modification, aperçu et planification locale de publications.
- Import privé d’images et vidéos, validation et association aux publications.
- File SQLite durable et worker séparé; un succès demande un identifiant de publication distant retourné par le connecteur.
- Connexion OAuth Bluesky prévue pour l’exécution locale avec le SDK AT Protocol et stockage de session chiffré. Aucun compte n’est réputé connecté avant consentement réussi.
- Studio texte relié à l’API OpenAI Responses lorsqu’une clé serveur est configurée. Aucune requête n’est envoyée sans confirmation explicite dans le formulaire. Les appels peuvent être facturés par le fournisseur.
- La génération d’images et de vidéos n’est pas encore intégrée. Les autres réseaux sont présents dans la vision, mais leurs connecteurs ne sont pas implémentés.

Une connexion OAuth réelle et un post distant n’ont pas été effectués pendant le développement. Ne considérez pas une publication comme réussie avant de voir sa confirmation distante dans l’historique.

## Démarrage local

Python 3.11 ou supérieur :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:OPENSOCIAL_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
$env:OPENSOCIAL_TOKEN_ENCRYPTION_KEY = python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python app.py
```

Ouvrez `http://127.0.0.1:5000` et créez un compte privé. L’application conserve sa base et ses fichiers dans `instance/`. `.env.example` documente les options; le fichier n’est pas chargé automatiquement.

## Connexions et diffusion Bluesky locale

L’autorisation nécessite le SDK installé depuis `requirements.txt` et une valeur `OPENSOCIAL_TOKEN_ENCRYPTION_KEY` stable et privée. Dans « Comptes sociaux », commencez le parcours OAuth Bluesky et approuvez l’application dans la fenêtre du fournisseur. La connexion utilise le mode loopback de l’SDK pour développement local; ce flux n’est pas une configuration de production hébergée. Un déploiement public réclame des métadonnées OAuth HTTPS, un domaine et des URI de redirection adaptés.

Pour exécuter une programmation indépendamment du navigateur, lancez un second processus :

```powershell
python -m app.worker
```

Une tâche « publier maintenant » est mise en file et n’est envoyée que lorsque le worker tourne. Le worker demande l’autorisation Bluesky `app.bsky.feed.post?action=create`. Les échecs dont le résultat distant est incertain deviennent terminaux pour éviter un doublon automatique. Les autres réseaux ne sont pas encore connectés.

## Studio IA

Configurez la clé hors du dépôt :

```powershell
$env:OPENAI_API_KEY = "votre-clé"
$env:OPENAI_MODEL = "gpt-4.1-mini"
```

Le studio propose une publication, des idées, une adaptation multi-réseaux et un script vidéo textuel. L’utilisateur doit confirmer l’envoi avant chaque appel. Vérifiez les tarifs et conditions actuels du compte fournisseur avant de confirmer. Les générations de visuels et de vidéos ne sont pas fournies.

## Vérifications

```powershell
python -m compileall -q app tests
python -m pytest -q
```

GitHub Actions lance compilation, tests et Bandit. Consultez les résultats de workflow sur l’onglet Actions du dépôt.

## Architecture

- `app/auth.py` — comptes et sessions applicatives.
- `app/posts.py`, `app/media.py` — contenus, médias et interface IA texte.
- `app/platforms/` — contrat de connecteur et implémentation Bluesky.
- `app/social.py` — parcours OAuth local.
- `app/scheduler.py`, `app/worker.py` — file durable, tentatives et diffusion.
- `app/workspace.py`, `app/db.py` — vues de travail et stockage SQLite.
- `tests/` — tests de parcours, isolation, médias et publication.

## Limites avant production

La version utilise SQLite, un stockage de fichiers local et des sessions Flask. Avant exposition publique, il faut une base de production, HTTPS, limites de débit, supervision, sauvegardes, politique de conservation et parcours OAuth Bluesky hébergé. Aucun connecteur Meta, Instagram, Threads, TikTok, YouTube, X, LinkedIn, Pinterest, Reddit ou Telegram n’est encore intégré. Les statistiques affichées sont des comptes locaux, pas des métriques d’audience distantes.

Voir [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md) et [CHANGELOG.md](CHANGELOG.md). Licence MIT : [LICENSE](LICENSE).

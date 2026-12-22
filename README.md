# OpenSocial AI

**OpenSocial AI vise à réunir la création, la planification et le suivi des publications sur plusieurs réseaux dans un seul espace.** Le dépôt avance vers cette plateforme par étapes vérifiables; il ne prétend pas encore publier sur les réseaux sociaux.

![Licence MIT](https://img.shields.io/badge/licence-MIT-6658d3) ![Flask](https://img.shields.io/badge/backend-Flask-222) ![Tests](https://github.com/Marcelrobertmangoubignoutou/opensocial-ai/actions/workflows/tests.yml/badge.svg)

## État actuel

L’interface locale comprend un tableau de bord, un éditeur de brouillons, une médiathèque, un studio IA informatif et des vues de comptes, calendrier et historique. Les pages de calendrier et d’historique lisent les tables de tâches et tentatives; elles restent vides lorsqu’aucune opération réelle n’existe.

Le moteur contient une file SQLite persistante et un worker séparé. Celui-ci accepte un connecteur enregistré, conserve les tentatives et ne marque la publication comme réussie qu’après réception d’un identifiant distant. **Aucun parcours OAuth ni connecteur de réseau social n’est actuellement actif** : il n’y a donc ni connexion de comptes ni publication réelle. Les pages d’état le signalent.

Le produit reste multi-réseaux. Les connecteurs seront ajoutés séparément après vérification de l’API, des permissions et des limites de chaque service.

| Plateforme visée | État dans ce dépôt |
|---|---|
| Facebook Pages, Instagram, Threads | Non intégré |
| TikTok, YouTube | Non intégré |
| X, Bluesky, LinkedIn | Non intégré |
| Pinterest, Reddit, Telegram | Non intégré |

La création de texte et d’images/vidéos par IA n’est pas activée. Aucune génération payante n’est appelée. Le prototype est à utilisateur unique, local et non prêt pour exposition publique.

## Aperçu

Pour inspecter l’interface localement, démarrez l’application avec les instructions ci-dessous et ouvrez `http://127.0.0.1:5000`. L’interface dispose d’une navigation latérale sur grand écran et d’une navigation horizontale adaptée aux petits écrans. Les états affichés proviennent de la base locale.

## Installation locale

Python 3.11 ou plus récent est recommandé.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

L’application est disponible à `http://127.0.0.1:5000`. Pour une session stable entre redémarrages, configurez une clé forte dans l’environnement du processus :

```powershell
$env:OPENSOCIAL_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

Les exemples de configuration sont dans [.env.example](.env.example). L’application ne charge pas automatiquement `.env`.

## Tests et vérifications

```powershell
python -m compileall -q app tests
python -m pytest -q
```

GitHub Actions exécute la compilation, les tests et Bandit sur Python 3.11 et 3.14. Pour exécuter le worker localement :

```powershell
python -m app.worker
```

Le worker nécessite un connecteur réel enregistré par le processus; sans lui, une tâche échoue fermé et suit la politique de reprise. Le lancement du worker seul ne rend pas une publication opérationnelle.

## Architecture

- `app/__init__.py` — fabrique Flask et enregistrement des pages.
- `app/posts.py` — validation et gestion des brouillons.
- `app/media.py` — validation, stockage local et médiathèque.
- `app/platforms/` — contrat et registre des connecteurs indépendants.
- `app/scheduler.py`, `app/worker.py` — file durable, reprises, tentatives et exécution hors navigateur.
- `app/workspace.py` — vues de comptes, calendrier et historique fondées sur l’état enregistré.
- `app/db.py` — schéma SQLite.
- `tests/` — tests de pages, médias et file de publication.

SQLite convient au développement local. Une version multiutilisateur et un worker de production demanderont une base adaptée, isolation par utilisateur, stockage de jetons chiffré, supervision du worker et configuration HTTPS.

## Sécurité

La version actuelle ne fournit pas encore de comptes applicatifs ni d’isolation multiutilisateur. Ne l’exposez pas publiquement. Les médias sont stockés hors du dossier statique; les images sont décodées et réencodées, mais les vidéos ne sont pas entièrement analysées par un décodeur. L’état détaillé et les limitations sont décrits dans [SECURITY.md](SECURITY.md).

## Feuille de route

1. Authentification, isolation des données et protection/chiffrement des jetons.
2. OAuth et premier connecteur confirmé, avec tests d’intégration simulés et sans post public de test.
3. Programmation depuis l’interface et calendrier reliés à la file, avec idempotence propre au fournisseur.
4. Connecteurs Meta, TikTok, YouTube, X, Bluesky, LinkedIn, Threads, Pinterest, Reddit et Telegram selon les accès accordés.
5. Services IA configurables, avec coût et autorisation explicités avant appel.
6. Statistiques issues uniquement des API réellement disponibles.

Voir [CONTRIBUTING.md](CONTRIBUTING.md) pour contribuer et [CHANGELOG.md](CHANGELOG.md) pour les changements.

## Licence

OpenSocial AI est distribué sous licence MIT. Voir [LICENSE](LICENSE).

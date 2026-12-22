# OpenSocial AI

OpenSocial AI est un projet open source qui vise à aider les créateurs, les entreprises et les associations à préparer et organiser leurs contenus pour les réseaux sociaux.

OpenSocial AI propose actuellement un tableau de bord local et un module de brouillons. Vous pouvez créer, consulter, modifier et supprimer des textes, choisir Facebook Pages, X ou Bluesky comme réseau cible, et prévisualiser le résultat. Les données sont stockées dans SQLite sous `instance/opensocial.sqlite3`.

Les statuts « programmé », « en traitement », « publié » et « échec » sont prévus dans le modèle, mais aucune tâche planifiée ni connexion sociale n’est encore implémentée. Un brouillon n’est jamais présenté comme publié. La génération IA et la gestion des médias ne sont pas encore disponibles.

## Démarrage sous Windows

Dans PowerShell, depuis le dossier du projet :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Ouvrez ensuite http://127.0.0.1:5000 dans votre navigateur. Le mode debug est désactivé par défaut. Pour l’activer pendant le développement local, lancez d’abord `$env:FLASK_DEBUG = "1"` dans PowerShell, puis `python app.py`. Pour garder les sessions de formulaire valides après un redémarrage, définissez une clé aléatoire dans le terminal avant de lancer le serveur :

```powershell
$env:OPENSOCIAL_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

Cette version ne comprend pas de comptes ni d’autorisations multi-utilisateur. Gardez le serveur sur votre machine; il n’est pas prêt à être exposé publiquement.

## Tests

```powershell
python -m pytest
```

## Fonctionnalités présentes

- Création et validation de brouillons pour Facebook Pages, X et Bluesky.
- Prévisualisation, modification et suppression des brouillons.
- Stockage SQLite local, requêtes SQL paramétrées, échappement HTML automatique et protection CSRF des formulaires.
- Aucune publication réelle, tâche de programmation, génération IA ou importation de média.

## Structure

- `app/` : fabrique Flask et modèles de pages.
- `app/db.py` : connexion SQLite et initialisation du schéma.
- `app/posts.py` : routes et validation des brouillons.
- `tests/` : tests automatisés de l’application.
- `app.py` : point d’entrée pour le démarrage local.

## Feuille de route

1. Importation sécurisée et bibliothèque de photos et vidéos.
2. Intégration d’un fournisseur d’images IA après vérification de ses API, coûts et conditions.
3. Architecture de génération vidéo en arrière-plan, sans stocker les fichiers dans SQLite.
4. Étude des API sociales officielles avant toute publication réelle.

Consultez [CONTRIBUTING.md](CONTRIBUTING.md) pour contribuer et [SECURITY.md](SECURITY.md) pour signaler un problème de sécurité.

## Licence

Ce projet est distribué sous licence MIT. Voir [LICENSE](LICENSE).

# OpenSocial AI

OpenSocial AI est un projet open source qui vise à aider les créateurs, les entreprises et les associations à préparer et organiser leurs contenus pour les réseaux sociaux.

OpenSocial AI propose actuellement un tableau de bord local, un module de brouillons et une bibliothèque multimédia. Vous pouvez créer, consulter, modifier et supprimer des textes, choisir Facebook Pages, X ou Bluesky comme réseau cible, prévisualiser le résultat, importer des photos et vidéos, et associer des médias aux brouillons. Les données sont stockées dans SQLite sous `instance/opensocial.sqlite3`; les fichiers sont sous `instance/uploads` par défaut, hors du dossier statique.

Les statuts « programmé », « en traitement », « publié » et « échec » sont prévus dans le modèle, mais aucune tâche planifiée ni connexion sociale n’est encore implémentée. Un brouillon n’est jamais présenté comme publié. Le studio IA indique que la génération d’images et de vidéos demande encore un fournisseur choisi, un adaptateur API et des identifiants configurés; aucune génération payante n’est lancée.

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
- Importation, aperçu, association et suppression de photos JPG/PNG/WebP et vidéos MP4/MOV/WebM.
- Contrôle du contenu réel, tailles et dimensions; les images sont réencodées et leurs métadonnées sont retirées.
- Stockage SQLite local, requêtes SQL paramétrées, échappement HTML automatique et protection CSRF des formulaires.
- Aucune publication réelle, tâche de programmation ou génération IA.

Les limites média peuvent être ajustées par variables d’environnement, par exemple `OPENSOCIAL_MAX_IMAGE_BYTES` et `OPENSOCIAL_MAX_VIDEO_BYTES`. Le fichier `.env.example` documente les valeurs; l’application lit l’environnement du processus et ne charge pas automatiquement `.env`.

## Structure

- `app/` : fabrique Flask et modèles de pages.
- `app/db.py` : connexion SQLite et initialisation du schéma.
- `app/posts.py` : routes et validation des brouillons.
- `app/media.py` : validation, stockage et bibliothèque multimédia.
- `tests/` : tests automatisés de l’application.
- `app.py` : point d’entrée pour le démarrage local.

## Feuille de route

1. Choisir et intégrer un fournisseur d’images IA, après vérification de son API, de ses coûts et de ses conditions.
2. Concevoir les générations vidéo asynchrones et le stockage externe des fichiers volumineux.
3. Étudier les API sociales officielles avant toute publication réelle.

Consultez [CONTRIBUTING.md](CONTRIBUTING.md) pour contribuer et [SECURITY.md](SECURITY.md) pour signaler un problème de sécurité.

## Licence

Ce projet est distribué sous licence MIT. Voir [LICENSE](LICENSE).

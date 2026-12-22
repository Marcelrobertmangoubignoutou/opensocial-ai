# OpenSocial AI

OpenSocial AI est un projet open source qui vise à aider les créateurs, les entreprises et les associations à préparer et organiser leurs contenus pour les réseaux sociaux.

Ce dépôt contient le premier socle de l’application : une page d’accueil Flask en français et des tests automatisés. Les fonctions de création assistée, de gestion des médias, de programmation et de publication seront développées par étapes. Aucune intégration de réseau social n’est déclarée disponible dans cette version.

## Démarrage sous Windows

Dans PowerShell, depuis le dossier du projet :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Ouvrez ensuite http://127.0.0.1:5000 dans votre navigateur. Le mode debug est désactivé par défaut. Pour l’activer pendant le développement local, lancez d’abord `$env:FLASK_DEBUG = "1"` dans PowerShell, puis `python app.py`. La clé `OPENSOCIAL_SECRET_KEY` n’est nécessaire que lorsqu’une fonctionnalité utilisant les sessions sera ajoutée; utilisez alors une valeur secrète et ne la publiez jamais.

## Tests

```powershell
python -m pytest
```

## Structure

- `app/` : fabrique Flask et modèles de pages.
- `tests/` : tests automatisés de l’application.
- `app.py` : point d’entrée pour le démarrage local.

## Feuille de route

1. Parcours de brouillon : créer, modifier et consulter un contenu.
2. Validation et stockage local des contenus.
3. Étude séparée des API officielles et de leurs autorisations.
4. Ajout progressif des fonctions IA, médias et programmation selon les besoins confirmés.

Consultez [CONTRIBUTING.md](CONTRIBUTING.md) pour contribuer et [SECURITY.md](SECURITY.md) pour signaler un problème de sécurité.

## Licence

Ce projet est distribué sous licence MIT. Voir [LICENSE](LICENSE).

# Contribuer

Merci de contribuer à OpenSocial AI. Le projet est encore en développement local; les contributions doivent préserver les données existantes et décrire clairement les limites réelles des services intégrés.

## Préparer l’environnement

Python 3.11 ou plus récent est recommandé.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Avant une proposition

- Gardez les routes HTTP, la logique de stockage et les connecteurs dans leurs modules dédiés.
- Utilisez des paramètres SQL, validez les entrées côté serveur et protégez toute mutation par CSRF.
- Ne commitez aucun fichier `.env`, jeton, mot de passe, base locale ou média utilisateur.
- N’ajoutez pas de bouton qui simule une connexion, une publication ou une génération IA. Signalez clairement les dépendances encore absentes.
- Préservez les brouillons et médias locaux pendant les changements de schéma; documentez toute migration nécessaire.
- Ajoutez des tests pour les nouveaux comportements, y compris les erreurs et les refus d’accès.

## Vérifications locales

```powershell
python -m compileall -q app tests
python -m pytest -q
python -m bandit -q -r app -ll
python -m pip_audit -l
```

Le dernier contrôle demande un accès réseau au registre des avis. Si le réseau est indisponible, indiquez-le au lieu de présenter les dépendances comme auditées.

## Pull requests

Décrivez le problème, le comportement livré, les tests exécutés et les limites restantes. Pour une intégration externe, précisez les permissions/API requises et utilisez des tests simulés; ne publiez pas de contenu réel et n’engagez pas de coût de service.

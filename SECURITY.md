# Sécurité

## Signaler une vulnérabilité

Ne publiez pas de détails exploitables d’une vulnérabilité dans une issue publique. Contactez le mainteneur du dépôt en privé via les moyens de signalement proposés par GitHub et fournissez une description, l’impact observé et les étapes minimales pour reproduire le problème.

N’incluez pas de mots de passe, de jetons actifs ni de données personnelles dans le signalement. Les rapports seront examinés dès que possible; aucune garantie de délai de réponse n’est donnée pour cette première version.

## Périmètre et état actuel

Cette version reste un outil de développement local à utilisateur unique. Elle n’a pas encore d’inscription, de connexion ni d’isolation des publications entre utilisateurs. Les tables de comptes sociaux ne signifient pas qu’un compte OAuth est connecté : aucun parcours OAuth ni connecteur de publication n’est actif. Ne l’exposez pas comme service public. Aucune version n’est actuellement déclarée prête pour production.

Les formulaires utilisent un jeton CSRF de session; les entrées sont validées avant l’enregistrement SQLite; les requêtes SQL sont paramétrées et les valeurs de modèle sont échappées par Jinja. Les médias sont enregistrés hors du dossier statique sous un nom aléatoire et servis avec un type contrôlé et `X-Content-Type-Options: nosniff`. Les images autorisées sont décodées, limitées en dimensions, réencodées et privées de leurs métadonnées. Les vidéos sont limitées en taille et identifiées par leur en-tête de conteneur, mais leur flux complet n’est pas analysé par un décodeur vidéo. Ces contrôles ne remplacent pas une authentification ou une revue de sécurité de production.

La file durable utilise un verrou transactionnel SQLite, des baux d’exécution, des reprises et un historique. Un worker peut reprendre une tâche après expiration du bail. Sans connecteur réel et mécanisme d’idempotence propre à la plateforme, elle ne garantit pas encore l’absence de doublons distants. Les services IA et les connexions sociales ne sont pas encore implémentés; aucun secret OAuth n’est actuellement stocké. Leur sécurité doit être évaluée avant leur ajout.

Les cookies de session ont `HttpOnly` et `SameSite=Lax`; `Secure` n’est pas activé automatiquement car l’application est conçue pour le développement local HTTP. En production, HTTPS et `SESSION_COOKIE_SECURE=True` seront nécessaires. La clé de session est aléatoire à chaque démarrage si `OPENSOCIAL_SECRET_KEY` n’est pas fournie : cela invalide alors les sessions au redémarrage. Les permissions effectives du dossier d’instance dépendent du compte et du système d’exploitation; l’application ne met pas en place de cloisonnement multiutilisateur. Les vues de comptes, calendrier et historique sont des lectures de données locales, pas des mécanismes d’autorisation.

## Contrôles effectués

Les tests automatisés vérifient actuellement les routes, les validations, le CSRF, l’échappement de sortie, la persistance de brouillons et les flux de médias et de file. Le workflow GitHub Actions compile, exécute pytest et lance Bandit. Ces contrôles ne sont pas un test d’intrusion et ne couvrent pas un service exposé sur Internet. Le contrôle de dépendances est distinct et nécessite l’accès au registre des avis.

## Avis de dépendance connu

L’audit local `pip-audit -l` du 22 décembre 2026 signale CVE-2026-137940 pour Pillow 13.0.0. L’avis concerne `ImageMath` lorsqu’une division entière ou un modulo est appliqué à une image hostile; le projet n’importe ni n’appelle `ImageMath`, refuse les TIFF et n’effectue pas cette opération. L’avis ne publie pas encore de version corrigée. Pillow reste nécessaire pour valider et assainir les images autorisées; réévaluer cet avis lors d’une nouvelle version de Pillow.

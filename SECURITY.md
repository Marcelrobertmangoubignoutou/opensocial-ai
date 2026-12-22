# Sécurité

## Signaler une vulnérabilité

Ne publiez pas de détails exploitables d’une vulnérabilité dans une issue publique. Contactez le mainteneur du dépôt en privé via les moyens de signalement proposés par GitHub et fournissez une description, l’impact observé et les étapes minimales pour reproduire le problème.

N’incluez pas de mots de passe, de jetons actifs ni de données personnelles dans le signalement. Les rapports seront examinés dès que possible; aucune garantie de délai de réponse n’est donnée pour cette première version.

## Périmètre et état actuel

Cette version comporte inscription et connexion, mots de passe hachés par Werkzeug, données de publications et médias filtrées par propriétaire, CSRF sur les requêtes POST et isolation vérifiée par tests. Elle demeure un produit local de développement, pas un service de production prêt à être exposé. Il n’y a pas encore de limitation de débit de connexion, réinitialisation de mot de passe, vérification d’adresse, MFA ni durcissement complet contre les attaques distribuées.

Les requêtes SQL sont paramétrées et Jinja échappe les valeurs par défaut. Les médias restent hors du dossier statique, reçoivent des noms aléatoires et sont servis avec `X-Content-Type-Options: nosniff` et `Cache-Control: private, no-store`. Les images autorisées sont décodées, limitées en dimensions et réencodées. Les vidéos sont limitées en taille et vérifiées par signature de conteneur; leur flux complet n’est pas inspecté par un décodeur spécialisé. Le stockage local et les droits d’accès du dossier dépendent du système et doivent être protégés par l’administrateur.

Le connecteur Bluesky utilise le flux OAuth local du SDK AT Protocol. Les jetons sont chiffrés avec Fernet; `OPENSOCIAL_TOKEN_ENCRYPTION_KEY` doit rester stable et secrète. Une erreur dont l’issue distante est inconnue est terminale afin d’éviter un repost automatique. Aucune publication publique n’a été faite pour les vérifications. Le parcours OAuth loopback vise le développement local; une configuration hébergée HTTPS et ses métadonnées OAuth ne sont pas fournies.

Le studio appelle OpenAI uniquement après configuration d’une clé serveur et confirmation de l’utilisateur. L’appel peut coûter de l’argent selon le compte et le modèle. La clé n’est pas sauvegardée dans SQLite ni renvoyée au navigateur. La génération d’images et de vidéos n’est pas intégrée.

Les cookies ont `HttpOnly` et `SameSite=Lax`. `Secure` n’est pas activé par défaut en HTTP local. Avant déploiement, imposer HTTPS et `SESSION_COOKIE_SECURE=True`, définir une clé de session fixe, ajouter contrôle de débit, base de données et stockage protégés, sauvegardes et supervision. Une clé de session aléatoire au démarrage invalide les sessions lors d’un redémarrage.

## Contrôles effectués

Les tests automatisés vérifient routes, CSRF, isolation entre utilisateurs, validations de médias, persistance et états de publication, ainsi que le refus des appels IA sans configuration ou confirmation de coût. GitHub Actions compile, exécute pytest et lance Bandit. Ces contrôles ne sont pas un test d’intrusion et ne couvrent pas un service exposé sur Internet. La vérification de vulnérabilités de dépendances est distincte; elle doit être relancée après chaque mise à jour des dépendances.

## Avis de dépendance connu

L’audit local `pip-audit -l` du 22 décembre 2026 signale CVE-2026-137940 pour Pillow 13.0.0. L’avis concerne `ImageMath` lorsqu’une division entière ou un modulo est appliqué à une image hostile; le projet n’importe ni n’appelle `ImageMath`, refuse les TIFF et n’effectue pas cette opération. L’avis ne publie pas encore de version corrigée. Pillow reste nécessaire pour valider et assainir les images autorisées; réévaluer cet avis lors d’une nouvelle version de Pillow.

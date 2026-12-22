# Sécurité

## Signaler une vulnérabilité

Ne publiez pas de détails exploitables d’une vulnérabilité dans une issue publique. Contactez le mainteneur du dépôt en privé via les moyens de signalement proposés par GitHub et fournissez une description, l’impact observé et les étapes minimales pour reproduire le problème.

N’incluez pas de mots de passe, de jetons actifs ni de données personnelles dans le signalement. Les rapports seront examinés dès que possible; aucune garantie de délai de réponse n’est donnée pour cette première version.

## Précautions actuelles

Cette version est un outil de développement local à utilisateur unique. Elle ne comprend pas de comptes, d’isolation entre utilisateurs, de stockage de jetons sociaux ou de publication vers des plateformes. Ne l’exposez pas comme service public.

Les formulaires de brouillon utilisent un jeton CSRF de session; les entrées sont validées avant l’enregistrement SQLite; les requêtes SQL sont paramétrées et les valeurs de modèle sont échappées par Jinja. Ces contrôles ne remplacent pas une authentification ou une revue de sécurité de production.

Les fichiers importés et les services IA ne sont pas encore implémentés. Leur sécurité doit être évaluée avant leur ajout; aucun fichier arbitraire ne doit être accepté et aucune clé de fournisseur ne doit être intégrée au dépôt.

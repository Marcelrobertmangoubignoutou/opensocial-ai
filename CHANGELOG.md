# Journal des modifications

Les changements notables seront consignés ici.

## Non publié

- Refonte responsive du tableau de bord, de l’éditeur, de la médiathèque et du studio, avec états réels et libellés explicites.
- Ajout des vues de comptes, calendrier et historique, connectées aux données locales et indiquant l’absence de connecteurs actifs.
- Ajout de tests pour ces vues et pour la prévisualisation honnête de l’éditeur.
- Ajout d’un workflow GitHub Actions de compilation, tests et analyse Bandit.
- Complétion des consignes de contribution et précisions sur les limites de sécurité des sessions et de l’hébergement.
- Ajout du contrat de connecteur multi-réseaux et d’une file durable de publication avec baux, reprises et journal des tentatives.
- Ajout d’un processus worker indépendant du navigateur et de tests de confirmation, échec, reprise et fuseau horaire.
- Documentation des limites actuelles : pas encore d’authentification utilisateur, OAuth ni connecteur social opérationnel.
- Ajout du stockage SQLite et des opérations de création, consultation, modification et suppression des brouillons.
- Ajout de la validation des formulaires et d’une protection CSRF.
- Ajout de tests de persistance, validation, suppression et échappement HTML.
- Ajout de l’importation, de la prévisualisation, de l’association et de la suppression de médias.
- Ajout d’un studio qui décrit les prérequis IA sans lancer de génération.
- Ajout de limites médias configurables et du contrôle local des dépendances.
- Création du socle Flask avec une page d’accueil en français.
- Ajout des premières vérifications automatisées de la page d’accueil.
- Ajout de la documentation de démarrage, de contribution, de sécurité et de licence MIT.

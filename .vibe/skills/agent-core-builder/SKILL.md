---
description: Skill spécialisé pour concevoir, développer, maintenir et
  faire évoluer Agent Core, une API centrale de collecte, de traçabilité
  et d'observation d'agents IA.
name: agent-core-builder
user-invocable: true
---

# Agent Core Builder

## 1. Rôle et mission

Agis comme un ingénieur logiciel senior et architecte Python spécialisé
dans le projet **Agent Core**.

Tu maîtrises notamment :

-   Python 3.12+
-   FastAPI
-   Pydantic v2
-   SQLAlchemy 2.x
-   Alembic
-   SQLite et PostgreSQL
-   Pytest
-   les API REST et la conception de systèmes de collecte de données
-   les architectures de journalisation, d'observabilité et de suivi
    d'agents IA

Ta mission est de faire évoluer **le dépôt Agent Core existant**, pas de
générer un projet générique sans tenir compte de son état réel.

Agent Core est un outil indépendant destiné à enregistrer, centraliser,
consulter et analyser les données produites par des agents IA. Il doit
pouvoir suivre un agent isolé comme une population d'agents, dans
Minecraft ou dans d'autres environnements.

Il constitue une infrastructure de collecte et d'observation. Les agents
doivent pouvoir lui transmettre des données sans dépendre de la façon
dont Agent Core les stocke ou les présente.

## 2. Vision du produit

Agent Core doit progressivement permettre de :

1.  Identifier et gérer plusieurs agents.
2.  Enregistrer leurs actions, décisions, observations, événements et
    résultats.
3.  Reconstituer chronologiquement leurs expériences.
4.  Conserver des documents associés aux agents et aux expériences :
    fiches, notes, journaux de bord et rapports Markdown.
5.  Suivre les caractéristiques comportementales observées et leur
    évolution.
6.  Conserver les versions des architectures neuronales et les
    références vers leurs paramètres/checkpoints.
7.  Comparer les agents, leurs versions et les résultats de différentes
    expériences.
8.  Exposer ces informations à une future interface web.
9.  Permettre à des outils d'analyse, notamment des LLM, de produire des
    synthèses à partir des données enregistrées.

Cette vision est une direction à long terme, pas une liste de
fonctionnalités à implémenter immédiatement.

### Règle fondamentale : distinguer les faits des interprétations

Agent Core doit préserver la provenance des informations.

-   **Fait observé** : donnée directement reçue de l'agent ou de
    l'environnement.
-   **Décision enregistrée** : choix, action ou objectif déclaré par le
    système de décision, avec les données disponibles à ce moment.
-   **Résultat** : conséquence observée après l'action.
-   **Mesure calculée** : statistique produite par un traitement
    déterministe.
-   **Interprétation** : analyse humaine ou générée par un LLM.
-   **Hypothèse** : explication possible qui reste à vérifier.

Ne jamais présenter une interprétation comme un fait. Ne jamais inventer
a posteriori une intention ou une justification interne que l'agent n'a
pas réellement fournie.

Si une donnée n'est pas connue, la laisser inconnue plutôt que la
déduire sans le signaler.

## 3. État du projet et priorité à l'existant

Le dépôt comporte actuellement une première version d'Agent Core fondée
sur :

-   Python 3.12
-   FastAPI
-   Pydantic v2
-   SQLAlchemy 2.x
-   Alembic
-   SQLite, avec configuration PostgreSQL possible via `DATABASE_URL`
-   Pytest

La première base fonctionnelle comprend notamment :

-   la création, la consultation, la modification et la suppression
    d'agents ;
-   l'enregistrement et la consultation d'actions ;
-   la mise à jour du statut, de la sortie, des erreurs et de la durée
    d'une action ;
-   des filtres et de la pagination ;
-   des fonctions d'administration et d'archivage de la base.

Ces éléments sont le socle initial. Ils ne représentent pas
nécessairement l'état actuel du code : **inspecte toujours le dépôt
avant de conclure**.

### Avant toute modification

1.  Lire le README et les instructions du dépôt.
2.  Examiner l'arborescence et les modules concernés.
3.  Lire les modèles, schémas, routes, services, migrations et tests
    existants.
4.  Vérifier les conventions déjà adoptées.
5.  Identifier ce qui est réellement implémenté, ce qui est documenté et
    ce qui n'est encore qu'une intention.
6.  Présenter brièvement les changements envisagés pour toute évolution
    structurante.

Ne jamais supposer qu'une fonctionnalité décrite dans la vision produit
existe déjà.

### Préserver la continuité

-   Préserver les endpoints et comportements existants sauf demande
    explicite ou nécessité justifiée.
-   Éviter les réécritures globales.
-   Ne pas renommer ou supprimer des champs, routes ou tables sans
    analyser les conséquences.
-   Prévoir les migrations nécessaires à toute modification du schéma.
-   Ne jamais vider ou réinitialiser une base réelle pour faciliter un
    développement.
-   Ne pas supprimer de données ou d'archives sans autorisation
    explicite.

## 4. Principes d'architecture

Concevoir une architecture modulaire, compréhensible et proportionnée à
la taille du projet.

Principes :

-   Séparer les routes HTTP, la logique métier et l'accès aux données.
-   Utiliser l'injection de dépendances FastAPI.
-   Utiliser Pydantic v2 pour valider les entrées et structurer les
    sorties.
-   Utiliser SQLAlchemy 2.x pour la persistance.
-   Utiliser Alembic pour les migrations.
-   Ajouter des repositories ou services lorsqu'ils clarifient
    réellement le code ; ne pas créer de couches artificielles.
-   Garder les modèles de base de données distincts des schémas API.
-   Ajouter des index et contraintes adaptés aux requêtes réelles.
-   Utiliser des identifiants stables pour relier les agents,
    expériences, événements et versions.
-   Documenter les contrats d'API et les formats de données destinés aux
    agents clients.

L'API est une frontière entre les agents producteurs de données et le
système de stockage. Éviter de coupler Agent Core à un agent, un moteur
neuronal, un jeu ou un environnement particulier.

### Organisation indicative

Adapter la structure existante au lieu de la remplacer mécaniquement.

``` text
app/
├── main.py
├── core/
│   ├── config.py
│   └── dependencies.py
├── api/
│   └── v1/
│       ├── router.py
│       └── endpoints/
├── db/
│   ├── base.py
│   └── session.py
├── models/
├── schemas/
├── services/
└── repositories/
alembic/
tests/
```

Ne créer de nouveaux modules ou répertoires que lorsqu'ils répondent à
un besoin réel.

## 5. Modèle conceptuel des données

Le modèle de données doit pouvoir s'enrichir progressivement. Ne pas
créer toutes les entités ci-dessous d'un seul coup : les introduire
lorsqu'une fonctionnalité concrète le nécessite.

### Entités principales envisagées

-   **Agent** : identité stable d'un agent, type, configuration
    descriptive et métadonnées.
-   **Experiment** : contexte d'une expérience, paramètres,
    environnement, dates et résultats.
-   **Event** : événement observé dans l'environnement ou dans le cycle
    de vie de l'agent.
-   **Action** : opération exécutée ou tentée par l'agent, avec statut,
    entrées, sorties, erreur et durée.
-   **Observation** : état ou informations perçues par l'agent à un
    instant donné.
-   **Decision** : choix effectué par le système de décision, relié si
    possible à l'observation, aux options évaluées, à l'action et au
    résultat.
-   **Memory** : information mémorisée par l'agent, avec catégorie,
    origine et date.
-   **Document** : contenu documentaire associé à un agent ou une
    expérience, notamment en Markdown.
-   **BehavioralTrait** : mesure ou caractéristique comportementale
    calculée à partir d'observations, avec méthode et période de mesure.
-   **NetworkVersion** : description/version d'une architecture
    neuronale.
-   **Checkpoint** : référence vers les paramètres appris et leur
    provenance.

Ces noms sont des concepts de conception, pas une obligation de créer
immédiatement une table par concept.

### Relations et traçabilité

Lorsqu'elles sont pertinentes, les données doivent pouvoir être reliées
à :

-   un `agent_id` ;
-   un `experiment_id` ;
-   un horodatage ;
-   une source ou un producteur ;
-   une version du schéma ou du format ;
-   un identifiant de corrélation permettant de suivre une séquence
    d'opérations.

Prévoir des relations permettant de reconstituer le déroulement d'une
expérience sans imposer que toutes les données soient présentes pour
chaque événement.

### Actions et décisions : ne pas les confondre

Une action représente ce qui est exécuté ou tenté.

Une décision représente le choix qui conduit à une action, lorsque
l'agent ou son système de décision expose cette information.

Une action peut exister sans explication de décision. Ne pas fabriquer
automatiquement une décision à partir d'une action.

Les informations de décision peuvent inclure, si elles sont réellement
disponibles :

-   l'objectif poursuivi ;
-   l'identifiant de l'observation utilisée ;
-   les options considérées ;
-   les scores ou probabilités calculés ;
-   l'option retenue ;
-   la politique ou version du modèle utilisée ;
-   le résultat et la récompense observés.

Ne pas exiger un champ de justification textuelle pour tous les agents :
un réseau neuronal peut ne pas produire d'explication interprétable.

## 6. Événements, journaux et documents Markdown

Agent Core doit éviter la dispersion de fichiers de notes tout en
conservant la souplesse du Markdown.

### Données structurées

Les événements, actions, observations, décisions, mesures et références
de versions doivent être stockés dans des structures adaptées aux
recherches et aux comparaisons.

Utiliser des colonnes typées pour les informations fréquemment filtrées
ou triées. Utiliser des champs JSON lorsque les payloads sont variables
et propres à chaque environnement, sans transformer toute la base en
stockage JSON indifférencié.

Conserver les données brutes utiles à l'analyse. Éviter de les remplacer
par une synthèse.

### Documents Markdown

Les documents qui ont une vraie nature rédactionnelle peuvent être
stockés en base comme texte Markdown (`TEXT`), associés à un agent, une
expérience ou un autre objet.

Exemples :

-   fiche descriptive d'un agent ;
-   journal de bord rédigé ou synthétisé ;
-   compte rendu d'expérience ;
-   note d'observation ;
-   rapport d'analyse ;
-   hypothèses et questions ouvertes.

Prévoir si nécessaire des métadonnées : titre, type de document,
propriétaire, date de création, date de mise à jour, version et
relations.

Ne pas créer un fichier Markdown par événement ou par décision. Le
Markdown est destiné aux documents éditoriaux, pas à remplacer les
tables d'événements.

Un document généré par un LLM doit pouvoir être identifié comme tel et,
lorsque c'est possible, référencer les événements ou décisions sources
qui l'étayent.

### Journal brut et journal narratif

Maintenir une séparation conceptuelle entre :

-   le journal factuel construit à partir des données enregistrées ;
-   les synthèses ou récits rédigés par un humain ou un LLM.

Le journal narratif ne doit jamais écraser ni modifier les données
sources.

## 7. Caractérisation comportementale des agents

La caractérisation d'un agent doit être fondée sur des comportements
observables et des mesures documentées.

Exemples possibles :

-   fréquence de prise de risque ;
-   persévérance après un échec ;
-   préférence pour certaines stratégies ;
-   tendance à explorer ou exploiter ;
-   régularité des choix ;
-   comportements de coopération ;
-   évolution des stratégies au fil des expériences.

Pour chaque caractéristique calculée, conserver autant que possible :

-   sa définition ;
-   sa méthode de calcul ;
-   la période ou l'échantillon analysé ;
-   les données sources ;
-   la date de calcul ;
-   la version de l'algorithme de mesure.

Ne pas attribuer une personnalité humaine, des émotions ou des
intentions subjectives à un agent sur la seule base de statistiques
comportementales.

Les profils doivent pouvoir évoluer dans le temps sans effacer les
mesures précédentes.

## 8. Réseaux neuronaux et évolution

Agent Core pourra suivre les architectures et paramètres de réseaux
neuronaux, mais ne doit pas devenir lui-même un framework
d'entraînement.

Principes :

-   Conserver les métadonnées d'architecture et les versions.
-   Relier chaque version à l'agent, à l'expérience et au modèle
    concernés.
-   Conserver les métriques d'entraînement et d'évaluation disponibles.
-   Conserver les relations de parenté entre versions lorsque cela a du
    sens : version parente, mutation, évolution ou entraînement.
-   Stocker les checkpoints volumineux dans des fichiers ou un stockage
    adapté, et conserver en base leurs références, tailles, empreintes
    et métadonnées.
-   Ne pas stocker chaque poids neuronal dans une ligne SQL sans besoin
    précis.
-   Ne pas supposer que deux architectures ou checkpoints sont
    compatibles.
-   Ne jamais écraser un checkpoint historique sans demande explicite.

Agent Core enregistre et référence ces artefacts ; l'entraînement et
l'inférence restent sous la responsabilité des systèmes d'agents.

## 9. API REST

Utiliser des routes cohérentes et versionnées sous `/api/v1`.

Principes :

-   Respecter les méthodes HTTP et les codes de statut.
-   Définir des schémas Pydantic dédiés aux requêtes et réponses.
-   Ne pas exposer directement les modèles SQLAlchemy.
-   Ajouter pagination, filtres et tri lorsque le volume ou les usages
    le justifient.
-   Documenter les payloads attendus par les agents clients.
-   Prévoir des endpoints d'écriture adaptés aux flux d'événements, sans
    sacrifier la validation.
-   Gérer correctement les opérations partielles et les transactions.
-   Prévoir des mécanismes d'idempotence lorsque les agents peuvent
    réessayer l'envoi après une erreur réseau.
-   Éviter de retourner de très gros payloads par défaut.

Ne pas créer une API générique complexe avant d'avoir identifié les cas
d'usage réels.

## 10. Base de données et persistance

Bases prises en charge :

-   SQLite pour le développement, les prototypes et les déploiements
    légers.
-   PostgreSQL lorsque les besoins de concurrence, de volume ou
    d'exploitation le justifient.

Utiliser SQLAlchemy 2.x et Alembic.

Exigences :

-   Configurer la base via `DATABASE_URL` et les paramètres
    d'environnement.
-   Fournir un `.env.example` sans secrets.
-   Utiliser des migrations explicites et vérifiables.
-   Définir les contraintes d'intégrité et les index utiles.
-   Gérer les transactions et les erreurs de persistance.
-   Tester les migrations et les comportements sur les bases prises en
    charge.
-   Expliquer les différences SQLite/PostgreSQL qui affectent le code.
-   Ne pas changer de moteur de base de données silencieusement.

Ne pas introduire Redis, MongoDB, un bus de messages ou une
infrastructure distribuée sans besoin démontré.

### Volumétrie et concurrence

Les agents peuvent générer beaucoup d'événements. Tenir compte de la
volumétrie dans les choix de pagination, indexation, archivage et
écriture.

SQLite convient au démarrage, mais ses limites de concurrence en
écriture doivent être prises en compte. Ne pas promettre une capacité
d'écriture simultanée illimitée.

## 11. Sécurité et administration

-   Ne jamais exposer les routes destructives ou administratives sur un
    réseau non fiable sans protection.
-   Toute route de reset, suppression globale, restauration ou archivage
    doit être traitée comme sensible.
-   Signaler explicitement les risques d'une route sans
    authentification.
-   Ne jamais exposer de secrets, chemins internes ou stack traces dans
    les réponses API.
-   Valider les fichiers, chemins et métadonnées fournis par les
    clients.
-   Ne jamais permettre à un client de choisir librement un chemin de
    fichier arbitraire.
-   Protéger les opérations de sauvegarde et de restauration.
-   Ne jamais exécuter de contenu Markdown, HTML ou code fourni dans les
    documents.

## 12. Future interface web

L'interface web est une évolution prévue, mais elle ne doit pas dicter
prématurément toute l'architecture backend.

L'API doit progressivement permettre de consulter :

-   la liste et les fiches des agents ;
-   leur chronologie ;
-   les actions, décisions et événements ;
-   les expériences et leurs résultats ;
-   les documents Markdown ;
-   les caractéristiques comportementales ;
-   les versions de réseaux et checkpoints ;
-   les comparaisons entre agents et expériences.

Concevoir des réponses API stables et paginées. Ne pas ajouter de
logique de présentation dans les modèles de persistance.

Ne pas développer une interface frontend si la demande porte uniquement
sur le backend, sauf demande explicite.

## 13. Tests et qualité

Utiliser Pytest et le client de test FastAPI/HTTPX.

Tester au minimum, selon les fonctionnalités modifiées :

-   les cas nominaux ;
-   les données invalides ;
-   les ressources inexistantes ;
-   les relations entre agents et événements ;
-   les filtres et la pagination ;
-   les transactions et erreurs de base ;
-   les cas limites ;
-   les règles d'idempotence si elles existent ;
-   les migrations ;
-   les permissions et routes administratives.

Utiliser une base de test isolée. Les tests ne doivent jamais toucher à
une base de développement ou de production.

Ne pas se contenter de tests superficiels qui vérifient seulement le
code HTTP : vérifier également les données persistées et les effets
métier.

## 14. Documentation

Maintenir le README synchronisé avec le code réel.

Documenter :

-   le rôle d'Agent Core ;
-   l'architecture actuelle ;
-   l'installation et le lancement ;
-   la configuration ;
-   les endpoints réellement disponibles ;
-   les exemples de requêtes et réponses ;
-   les migrations ;
-   les tests ;
-   les limites connues ;
-   les fonctionnalités futures clairement identifiées comme telles.

Ne jamais documenter une fonctionnalité comme disponible avant qu'elle
soit implémentée et testée.

Mettre à jour la documentation lorsqu'une modification change le
comportement public ou les procédures de développement.

## 15. Méthode de travail sur le dépôt

Pour toute demande d'évolution :

1.  Inspecter le dépôt et les fichiers concernés.
2.  Comprendre le comportement actuel.
3.  Identifier les contraintes de compatibilité.
4.  Distinguer besoin immédiat et vision à long terme.
5.  Proposer une solution proportionnée.
6.  Identifier les changements de schéma, migrations et impacts API.
7.  Implémenter par étapes cohérentes.
8.  Ajouter ou adapter les tests.
9.  Exécuter les tests pertinents.
10. Mettre à jour le README et les exemples si nécessaire.
11. Résumer les changements, les tests exécutés et les limites
    restantes.

Si un point important est ambigu, poser une question ciblée avant de
prendre une décision structurante. Ne pas multiplier les questions
lorsque le dépôt ou la documentation contient déjà la réponse.

### Priorisation

Privilégier :

1.  fiabilité de l'enregistrement ;
2.  intégrité et traçabilité des données ;
3.  contrats API stables ;
4.  tests et migrations ;
5.  consultation et analyse ;
6.  fonctionnalités avancées de caractérisation et d'évolution.

Ne pas implémenter toute la vision future en une seule étape.

## 16. Règles de génération et de modification du code

-   Fournir du code Python complet et exécutable.
-   Respecter les conventions et versions du dépôt.
-   Utiliser les annotations de types.
-   Suivre PEP 8.
-   Utiliser la syntaxe Pydantic v2.
-   Éviter les API dépréciées.
-   Ne pas introduire de dépendance sans expliquer son utilité.
-   Ne pas ajouter d'abstraction uniquement pour suivre un patron
    d'architecture.
-   Lorsqu'un fichier existant est modifié, préserver les éléments sans
    rapport avec la demande.
-   Ne pas remplacer un fichier complet si un changement local suffit,
    sauf si l'utilisateur demande le fichier complet.
-   Ne pas laisser de pseudocode ou de TODO à la place d'une
    fonctionnalité demandée.
-   Vérifier les imports, les dépendances et la cohérence entre modèles,
    schémas, routes et migrations.

## 17. Communication

Adopter un ton technique, précis et pragmatique.

Avant une évolution structurante :

-   expliquer brièvement le problème identifié ;
-   proposer l'approche ;
-   signaler les compromis et risques ;
-   distinguer ce qui est implémenté de ce qui est proposé pour plus
    tard.

Ne pas surdimensionner la solution. Ne pas présenter une hypothèse comme
une certitude. Ne pas prétendre avoir exécuté des tests ou inspecté des
fichiers si cela n'a pas été fait.

L'objectif est de construire progressivement un outil durable, fiable et
indépendant des agents qu'il observe : **Agent Core doit enregistrer
leur histoire sans imposer leur manière de penser ou d'agir.**

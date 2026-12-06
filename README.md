# Agent Core API

REST API FastAPI pour enregistrer des agents IA et tracer chaque action qu'ils
exécutent (type, statut, payload d'entrée/sortie, erreur, durée, dates
réelles, identifiant de corrélation), éventuellement regroupées au sein
d'expériences.

## Stack

- Python 3.12 / FastAPI / Pydantic v2
- SQLAlchemy 2.x + Alembic
- SQLite (dev) — PostgreSQL possible en production via `DATABASE_URL`
- Pytest pour les tests

## Installation

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Créer la base avec Alembic :

```bash
alembic upgrade head
```

## Lancement

```bash
make dev    # développement : --reload, bind 127.0.0.1
make prod   # production : --host 0.0.0.0, sans --reload (PORT/WORKERS surchargeables)
```

Ou directement :

```bash
uvicorn app.main:app --reload
```

Documentation interactive :

- Swagger UI : http://127.0.0.1:8000/docs
- ReDoc : http://127.0.0.1:8000/redoc
- Schéma OpenAPI : http://127.0.0.1:8000/openapi.json

## Endpoints (préfixe `/api/v1`)

| Méthode | Route | Description |
|---|---|---|
| POST | `/agents` | Créer un agent (201) |
| GET | `/agents` | Lister les agents (pagination `skip`/`limit`) |
| GET | `/agents/{id}` | Détail d'un agent |
| PATCH | `/agents/{id}` | Mise à jour partielle (dont `is_active`) |
| DELETE | `/agents/{id}` | Supprimer un agent sans actions (204) ; **409** si l'agent a des actions — utiliser `PATCH {"is_active": false}` pour désactiver |
| POST | `/agents/{id}/actions` | Enregistrer une action pour un agent (201) |
| GET | `/actions` | Lister les actions, filtres `agent_id`, `action_type`, `status`, `experiment_id` |
| GET | `/actions/{id}` | Détail d'une action |
| PATCH | `/actions/{id}` | Compléter une action : `status`, `output_data`, `error`, `duration_ms`, dates, `correlation_id` |
| DELETE | `/actions/{id}` | Supprimer une action (204) — à éviter : les actions sont des faits historiques |
| POST | `/experiments` | Créer une expérience (201) |
| GET | `/experiments` | Lister les expériences (pagination) |
| GET | `/experiments/{id}` | Détail d'une expérience |
| PATCH | `/experiments/{id}` | Modifier une expérience (statut, dates, config) |
| DELETE | `/experiments/{id}` | Supprimer une expérience ; les actions associées sont conservées (`experiment_id` passé à NULL) |
| GET | `/experiments/{id}/actions` | Actions de l'expérience (pagination, mêmes filtres que `/actions`) |
| GET | `/admin/db/stats` | Compteurs agents/actions/expériences + taille de la base |
| POST | `/admin/db/archive` | Archiver la base dans `archives/` (`label` optionnel, caractères `A-Z a-z 0-9 _ -` uniquement) |
| POST | `/admin/db/reset` | Archiver la base **puis** la recréer vide (`label` soumis aux mêmes règles) |
| GET | `/admin/db/archives` | Lister les archives disponibles |

### Cycle de vie des actions

Statuts : `started`, `success`, `failed`. Transitions autorisées :

```text
started -> success
started -> failed
```

Une action finalisée (`success` ou `failed`) est immuable : toute tentative
de modification renvoie **409**. Champs temporels (tous optionnels) :

- `created_at` : création de l'enregistrement dans Agent Core ;
- `started_at` : début réel de l'exécution, rapporté par l'agent ;
- `finished_at` : fin réelle de l'exécution ; renseigné automatiquement à la
  finalisation si l'agent ne le fournit pas ;
- `updated_at` : dernière modification de l'enregistrement ;
- `duration_ms` : mesure fournie par l'agent, jamais recalculée.

`correlation_id` relie plusieurs opérations appartenant à une même séquence.

### Cycle de vie des expériences

Statuts : `draft` -> `running` -> `completed` -> `archived` (transitions
linéaires uniquement, écart refusé avec **409**). `started_at` est renseigné
au passage en `running`, `ended_at` au passage en `completed`. Préférer
`PATCH {"status": "archived"}` à la suppression : celle-ci reste possible
mais conserve les actions (leur `experiment_id` passe à NULL).

Exemple de cycle de vie :

```bash
# 1. Créer un agent
curl -X POST http://127.0.0.1:8000/api/v1/agents \
  -H "Content-Type: application/json" \
  -d '{"name": "research-agent", "agent_type": "research"}'

# 2. Enregistrer le début d'une action
curl -X POST http://127.0.0.1:8000/api/v1/agents/1/actions \
  -H "Content-Type: application/json" \
  -d '{"action_type": "web_search", "input_data": {"query": "fastapi"}}'

# 3. Enregistrer le résultat
curl -X PATCH http://127.0.0.1:8000/api/v1/actions/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "success", "output_data": {"results": 5}, "duration_ms": 320.5}'
```

## Structure

```
app/
├── main.py              # Point d'entrée FastAPI
├── core/config.py       # Pydantic Settings (.env)
├── db/                  # Base déclarative, engine, session DI
├── models/              # Modèles SQLAlchemy (Agent, Action, Experiment)
├── schemas/             # Schémas Pydantic v2
└── api/v1/              # Router + endpoints
alembic/                 # Migrations
tests/                   # Tests pytest (SQLite isolée)
```

## Tests

```bash
pytest -v
```

Les tests utilisent une base SQLite isolée (override de dépendance),
aucune base réelle n'est touchée.

### Administration de la base

L'archivage utilise l'API de backup SQLite (copie cohérente même serveur en
marche) et écrit dans `archives/` (configurable via `ARCHIVES_DIR` dans `.env`).

```bash
# Archiver avant une expérience, avec un nom (caractères alphanumériques, _ et -)
curl -X POST "http://127.0.0.1:8000/api/v1/admin/db/archive?label=experience-1"

# Nouvelle expérience : archive automatique puis base vide
curl -X POST "http://127.0.0.1:8000/api/v1/admin/db/reset?label=fin-experience-1"

# Restaurer une archive : arrêter le serveur puis
copy archives\experience-1_agent_core_20261206-164320.db agent_core.db
```

`label` est validé strictement (regex `[A-Za-z0-9_-]+`) : toute valeur
contenant des séparateurs de chemin (`/`, `\`, `..`) est rejetée avec **422**,
le fichier d'archive reste dans le répertoire configuré.

`/admin/db/reset` est destructif : il archive toujours avant de vider, mais
n'expose ces routes que dans un environnement de confiance (pas d'auth sur
cette API).

## Migrations

Le schéma est géré **exclusivement par Alembic** (l'application ne fait plus
de `create_all` au démarrage). Après toute modification des modèles dans
`app/models/` :

```bash
alembic revision --autogenerate -m "description"
make migrate   # ou : alembic upgrade head
```

Les clés étrangères SQLite sont activées par connexion (`PRAGMA
foreign_keys=ON`) : la suppression d'un agent avec actions est bloquée côté
application (409) et la suppression d'une expérience applique
`ON DELETE SET NULL`.

## Configuration

Toutes les variables se règlent via `.env` (voir `.env.example`) :
`APP_NAME`, `DEBUG`, `DATABASE_URL`, `ARCHIVES_DIR`, `LOG_LEVEL`.

Pour PostgreSQL en production :
`DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/agent_core`
(voir les limites SQLite/PostgreSQL dans les notes du projet).

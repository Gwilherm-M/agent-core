# Arborescence du dépôt Agent Core

Schéma complet du dépôt au 6 décembre 2025 (après durcissement et ajout des
expériences). Les artefacts d'exécution (`agent_core.db`, `archives/`,
`.venv/`, caches) existent en local mais sont ignorés par git via
`.gitignore`.

```text
agent-core/
├── .env.example                  # Modèle de configuration (APP_NAME, DEBUG, LOG_LEVEL, DATABASE_URL, ARCHIVES_DIR)
├── .gitignore                    # Exclut .venv, caches, .env, *.db, archives/
├── Makefile                      # make dev / make prod / make migrate (alembic upgrade head)
├── README.md                     # Installation, lancement, endpoints, cycles de vie, admin, migrations
├── alembic.ini                   # Config Alembic (URL lue depuis DATABASE_URL via alembic/env.py)
├── requirements.txt              # Dépendances runtime (fastapi, uvicorn, sqlalchemy, pydantic, alembic)
├── requirements-dev.txt          # Runtime + pytest, httpx
├── arborescence.md               # Ce fichier
│
├── app/                          # Application FastAPI
│   ├── __init__.py
│   ├── main.py                   # Point d'entrée : app, lifespan (schéma 100% Alembic, plus de create_all),
│   │                             #   logging configuré ici, handler 500 avec logger.exception
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   └── config.py             # Pydantic Settings (.env) : app_name, debug, log_level, database_url, archives_dir
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py         # Agrège les routers agents, actions, experiments, admin sous /api/v1
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── agents.py     # CRUD /agents (pagination, 404, 409 nom dupliqué, 409 delete si actions)
│   │           ├── actions.py    # /agents/{id}/actions (POST), /actions (GET filtré, PATCH, DELETE),
│   │           │                 #   transitions started->success|failed (409 sinon), immutabilité terminale
│   │           ├── experiments.py# CRUD /experiments (pagination, transitions draft->running->completed->archived),
│   │           │                 #   GET /experiments/{id}/actions
│   │           └── admin.py      # /admin/db : stats, archive, reset (archive avant), archives ; label validé (422)
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py               # DeclarativeBase (Base)
│   │   ├── session.py            # Engine (cache par URL), PRAGMA foreign_keys=ON sur SQLite, SessionLocal, get_db
│   │   └── admin.py              # archive_database (backup SQLite, label restreint à [A-Za-z0-9_-]+),
│   │                             #   reset_database, get_database_path
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── agent.py              # Modèle Agent (name unique, description, agent_type, is_active, timestamps)
│   │   ├── action.py             # Modèle Action (agent_id FK RESTRICT, experiment_id FK SET NULL,
│   │   │                         #   action_type, status + transitions, JSON E/S, erreur, durée,
│   │   │                         #   started_at, finished_at, correlation_id (index), updated_at)
│   │   └── experiment.py         # Modèle Experiment (name unique, description, status + transitions,
│   │                             #   config JSON, started_at, ended_at, timestamps)
│   │
│   └── schemas/
│       ├── __init__.py
│       ├── agent.py              # AgentCreate / AgentUpdate / AgentResponse / AgentListResponse (+ is_active)
│       ├── action.py             # ActionCreate / ActionUpdate / ActionResponse / ActionListResponse
│       │                         #   (+ experiment_id, started_at, finished_at, correlation_id, updated_at)
│       └── experiment.py         # ExperimentCreate / ExperimentUpdate / ExperimentResponse / ExperimentListResponse
│
├── alembic/                      # Migrations (source unique de vérité du schéma)
│   ├── env.py                    # Injecte DATABASE_URL, render_as_batch pour SQLite
│   ├── script.py.mako            # Template des révisions
│   └── versions/
│       ├── 0001_initial.py       # Tables agents + actions, index et FK CASCADE (révision historique)
│       └── 0002_experiments_and_chronology.py
│                                 # Table experiments ; actions : experiment_id (FK SET NULL, index),
│                                 #   started_at, finished_at, correlation_id (index), updated_at,
│                                 #   FK agent_id -> RESTRICT ; agents : is_active
│
├── tests/                        # Pytest, base SQLite fichier isolée (tmp_path)
│   ├── __init__.py
│   ├── conftest.py               # Fixtures : db_session (engine tmp via get_engine, pragma FK), client, created_agent
│   ├── test_agents.py            # CRUD agents : nominal, 409, 422, 404, pagination, delete 409 si actions, is_active
│   ├── test_actions.py           # Actions : création, filtres, transitions, immutabilité, finished_at, experiment_id
│   ├── test_experiments.py       # Expériences : CRUD, lifecycle, transitions invalides, dates, multi-agents, SET NULL
│   ├── test_admin.py             # Admin : stats, archive (labels valides/invalides, anti-traversée), reset, archives
│   └── test_migrations.py        # Alembic : upgrade vierge, downgrade + réapplication, préservation des données, FK
│
├── .vibe/
│   └── skills/
│       └── agent-core-builder/   # Skill projet Agent Core (rôle, vision, règles d'évolution)
│           └── SKILL.md
│
├── legacy/
│   └── skills/
│       └── SKILL.md              # Ancienne version du skill (fastapi-rest-builder générique)
│
├── agent_core.db                 # [runtime, gitignore] Base SQLite de développement
├── archives/                     # [runtime, gitignore] Archives de la base (backups horodatés)
└── .venv/                        # [runtime, gitignore] Environnement virtuel Python 3.12
```

## Vue logique des routes (préfixe `/api/v1`)

```text
/agents                       POST | GET | GET/{id} | PATCH/{id} | DELETE/{id} (409 si actions)
/agents/{id}/actions          POST
/actions                      GET (filtres agent_id, action_type, status, experiment_id + pagination)
/actions/{id}                 GET | PATCH (transitions contrôlées) | DELETE
/experiments                  POST | GET (pagination)
/experiments/{id}             GET | PATCH (transitions contrôlées) | DELETE (SET NULL sur les actions)
/experiments/{id}/actions     GET (pagination, mêmes filtres que /actions)
/admin/db/stats               GET
/admin/db/archive             POST (label optionnel, [A-Za-z0-9_-]+ uniquement)
/admin/db/reset               POST (archive automatique puis base vide, label restreint)
/admin/db/archives            GET
```

## Modèle de données actuel

```text
agents (1) ----< (*) actions >---- (0..1) experiments
  id                  id                        id
  name (unique)       agent_id FK RESTRICT      name (unique)
  description         experiment_id FK SET NULL description
  agent_type          action_type (index)       status: draft | running |
  is_active           status: started |           completed | archived
  created_at            success | failed (idx)  config JSON
  updated_at          input_data | output_data  started_at | ended_at
                      error | duration_ms       created_at | updated_at
                      started_at | finished_at
                      correlation_id (index)
                      created_at (index) | updated_at
```

Transitions d'action : `started -> success | failed` ; une action finalisée
est immuable (409). Transitions d'expérience : `draft -> running ->
completed -> archived`. Suppression d'un agent avec actions : 409
(désactivation logique via `is_active` à la place).

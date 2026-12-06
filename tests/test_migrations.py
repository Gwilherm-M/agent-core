"""Migration tests: apply, downgrade, re-apply, and verify data preservation.

Alembic is driven in-process against a temporary SQLite file. The DATABASE_URL
environment variable is set before each run so that alembic/env.py resolves the
same URL through the application settings.
"""
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.core.config import get_settings

BASE_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture()
def migration_db(tmp_path, monkeypatch):
    db_file = tmp_path / "migration.db"
    url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    yield url, db_file
    get_settings.cache_clear()


def _alembic_config() -> Config:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    return cfg


def _upgrade(revision: str = "head") -> None:
    command.upgrade(_alembic_config(), revision)


def _downgrade(revision: str) -> None:
    command.downgrade(_alembic_config(), revision)


def _tables(db_file: Path) -> set[str]:
    with sqlite3.connect(str(db_file)) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    return {row[0] for row in rows}


def test_upgrade_from_scratch_creates_all_tables(migration_db):
    _, db_file = migration_db
    _upgrade()
    tables = _tables(db_file)
    assert {"agents", "actions", "experiments", "alembic_version"} <= tables


def test_downgrade_then_reapply(migration_db):
    _, db_file = migration_db
    _upgrade()
    _downgrade("0001")
    tables = _tables(db_file)
    assert "experiments" not in tables
    with sqlite3.connect(str(db_file)) as conn:
        action_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(actions)").fetchall()
        }
    assert "experiment_id" not in action_columns

    _upgrade()
    assert "experiments" in _tables(db_file)


def test_upgrade_preserves_existing_data(migration_db):
    _, db_file = migration_db
    _upgrade("0001")

    with sqlite3.connect(str(db_file)) as conn:
        conn.execute(
            "INSERT INTO agents (name, description, agent_type, created_at, updated_at) "
            "VALUES ('legacy-agent', 'created before migration', 'legacy', "
            "'2025-01-01 00:00:00', '2025-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO actions (agent_id, action_type, status, input_data, "
            "output_data, error, duration_ms, created_at) "
            "VALUES (1, 'search', 'started', '{\"q\": 1}', NULL, NULL, NULL, "
            "'2025-01-01 00:00:01')"
        )
        conn.commit()

    _upgrade()

    with sqlite3.connect(str(db_file)) as conn:
        agent = conn.execute(
            "SELECT name, is_active FROM agents WHERE id = 1"
        ).fetchone()
        action = conn.execute(
            "SELECT action_type, status, experiment_id, started_at, "
            "finished_at, updated_at, correlation_id "
            "FROM actions WHERE id = 1"
        ).fetchone()

    assert agent == ("legacy-agent", 1)
    assert action == ("search", "started", None, None, None, None, None)


def test_foreign_keys_restrict_agent_delete_and_null_experiment(migration_db):
    _, db_file = migration_db
    _upgrade()

    with sqlite3.connect(str(db_file)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(
            "INSERT INTO agents (name, created_at, updated_at) "
            "VALUES ('a1', '2025-01-01 00:00:00', '2025-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO experiments (name, status, created_at, updated_at) "
            "VALUES ('e1', 'running', '2025-01-01 00:00:00', '2025-01-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO actions (agent_id, experiment_id, action_type, status, created_at) "
            "VALUES (1, 1, 'search', 'started', '2025-01-01 00:00:01')"
        )
        conn.commit()

        # Deleting an agent with actions is refused (RESTRICT): history survives.
        try:
            conn.execute("DELETE FROM agents WHERE id = 1")
            refused = False
        except sqlite3.IntegrityError:
            refused = True
        conn.rollback()
        assert refused, "agent deletion should be restricted while actions exist"

        # Deleting an experiment detaches its actions instead of losing them.
        conn.execute("DELETE FROM experiments WHERE id = 1")
        conn.commit()
        action = conn.execute(
            "SELECT agent_id, experiment_id, action_type FROM actions WHERE id = 1"
        ).fetchone()
        assert action == (1, None, "search")

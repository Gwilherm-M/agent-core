import pytest

from app.core.config import get_settings


@pytest.fixture()
def archives_dir(tmp_path, monkeypatch):
    target = tmp_path / "archives"
    monkeypatch.setenv("ARCHIVES_DIR", str(target))
    get_settings.cache_clear()
    yield target
    get_settings.cache_clear()


def test_stats_counts_rows_and_size(client, created_agent, archives_dir):
    client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "search"},
    )

    response = client.get("/api/v1/admin/db/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["agents"] == 1
    assert data["actions"] == 1
    assert data["size_bytes"] > 0
    assert data["database_path"].endswith(".db")


def test_archive_creates_timestamped_copy(client, created_agent, archives_dir):
    response = client.post("/api/v1/admin/db/archive?label=experience-1")
    assert response.status_code == 201
    data = response.json()
    assert "experience-1" in data["archived_to"]
    assert data["size_bytes"] > 0
    assert archives_dir.exists()
    assert len(list(archives_dir.iterdir())) == 1


def test_archive_two_copies_do_not_collide(client, archives_dir):
    assert client.post("/api/v1/admin/db/archive").status_code == 201
    assert client.post("/api/v1/admin/db/archive").status_code == 201
    assert len(list(archives_dir.iterdir())) == 2


@pytest.mark.parametrize(
    "label",
    [
        "../evil",
        "..\\evil",
        "a/b",
        "a b",
        "label;drop",
        "label%20x",
        "",
        "e" * 101,
    ],
)
def test_archive_rejects_invalid_labels(client, archives_dir, label):
    response = client.post(f"/api/v1/admin/db/archive?label={label}")
    assert response.status_code == 422
    # Nothing was written anywhere.
    assert not archives_dir.exists() or len(list(archives_dir.iterdir())) == 0


def test_archive_traversal_label_cannot_escape_archives_dir(client, archives_dir, tmp_path):
    encoded = "../pwned"
    response = client.post(f"/api/v1/admin/db/archive?label={encoded}")
    assert response.status_code == 422
    assert not (tmp_path.parent / "pwned.db").exists() and not (tmp_path / "pwned.db").exists()
    assert not list(archives_dir.glob("pwned*"))


def test_list_archives(client, archives_dir):
    assert client.post("/api/v1/admin/db/archive?label=run-a").status_code == 201

    response = client.get("/api/v1/admin/db/archives")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["name"].startswith("run-a_")


def test_reset_archives_then_recreates_empty(client, created_agent, archives_dir):
    agent_id = created_agent["id"]
    client.post(
        f"/api/v1/agents/{agent_id}/actions",
        json={"action_type": "search"},
    )

    response = client.post("/api/v1/admin/db/reset?label=before-reset")
    assert response.status_code == 200
    assert response.json()["recreated"] is True

    # Data is gone...
    stats = client.get("/api/v1/admin/db/stats").json()
    assert stats["agents"] == 0
    assert stats["actions"] == 0

    # ...but archived first.
    assert len(list(archives_dir.iterdir())) == 1
    assert "before-reset" in client.get("/api/v1/admin/db/archives").json()["items"][0]["name"]

    # The API still works after the reset.
    new_agent = client.post("/api/v1/agents", json={"name": "fresh"}).json()
    assert new_agent["id"] == 1


def test_get_database_path_rejects_memory_db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db.admin import get_database_path

    engine = create_engine("sqlite://")
    db = sessionmaker(bind=engine)()
    try:
        with pytest.raises(ValueError):
            get_database_path(db)
    finally:
        db.close()
        engine.dispose()

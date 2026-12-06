def test_create_experiment_draft(client):
    response = client.post(
        "/api/v1/experiments",
        json={
            "name": "minecraft-survival-1",
            "description": "Survival run",
            "config": {"seed": 42},
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "draft"
    assert data["started_at"] is None
    assert data["ended_at"] is None
    assert data["config"] == {"seed": 42}
    assert data["id"] == 1


def test_create_running_experiment_sets_started_at(client):
    response = client.post(
        "/api/v1/experiments",
        json={"name": "running-exp", "status": "running"},
    )
    assert response.status_code == 201
    assert response.json()["started_at"] is not None


def test_create_experiment_invalid_initial_status_returns_422(client):
    response = client.post(
        "/api/v1/experiments", json={"name": "bad", "status": "completed"}
    )
    assert response.status_code == 422


def test_create_experiment_duplicate_name_returns_409(client):
    assert client.post("/api/v1/experiments", json={"name": "same"}).status_code == 201
    assert client.post("/api/v1/experiments", json={"name": "same"}).status_code == 409


def test_get_experiment_not_found(client):
    assert client.get("/api/v1/experiments/999").status_code == 404


def test_list_experiments_pagination(client):
    for i in range(3):
        client.post("/api/v1/experiments", json={"name": f"exp-{i}"})

    data = client.get("/api/v1/experiments").json()
    assert data["total"] == 3
    assert len(data["items"]) == 3

    paginated = client.get("/api/v1/experiments?skip=1&limit=1").json()
    assert paginated["total"] == 3
    assert len(paginated["items"]) == 1
    assert paginated["items"][0]["name"] == "exp-1"


def test_full_lifecycle_transitions(client):
    experiment = client.post(
        "/api/v1/experiments", json={"name": "lifecycle"}
    ).json()
    exp_id = experiment["id"]

    running = client.patch(f"/api/v1/experiments/{exp_id}", json={"status": "running"})
    assert running.status_code == 200
    assert running.json()["started_at"] is not None

    completed = client.patch(
        f"/api/v1/experiments/{exp_id}", json={"status": "completed"}
    )
    assert completed.status_code == 200
    assert completed.json()["ended_at"] is not None

    archived = client.patch(
        f"/api/v1/experiments/{exp_id}", json={"status": "archived"}
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"


def test_invalid_transitions_return_409(client):
    experiment = client.post("/api/v1/experiments", json={"name": "transitions"}).json()
    exp_id = experiment["id"]

    # draft -> completed, draft -> archived, running -> draft: all invalid.
    for target in ("completed", "archived"):
        response = client.patch(
            f"/api/v1/experiments/{exp_id}", json={"status": target}
        )
        assert response.status_code == 409, target
        assert "Invalid status transition" in response.json()["detail"]

    client.patch(f"/api/v1/experiments/{exp_id}", json={"status": "running"})
    response = client.patch(
        f"/api/v1/experiments/{exp_id}", json={"status": "draft"}
    )
    assert response.status_code == 409


def test_archived_experiment_cannot_change_status(client):
    experiment = client.post("/api/v1/experiments", json={"name": "frozen"}).json()
    exp_id = experiment["id"]
    for status_value in ("running", "completed", "archived"):
        client.patch(f"/api/v1/experiments/{exp_id}", json={"status": status_value})

    response = client.patch(
        f"/api/v1/experiments/{exp_id}", json={"status": "draft"}
    )
    assert response.status_code == 409


def test_update_experiment_rejects_inconsistent_dates(client):
    experiment = client.post(
        "/api/v1/experiments", json={"name": "dates", "status": "running"}
    ).json()

    response = client.patch(
        f"/api/v1/experiments/{experiment['id']}",
        json={
            "started_at": "2025-12-10T00:00:00Z",
            "ended_at": "2025-12-01T00:00:00Z",
        },
    )
    assert response.status_code == 422
    assert "earlier" in response.json()["detail"]


def test_experiment_with_actions_from_multiple_agents(client):
    exp = client.post("/api/v1/experiments", json={"name": "shared"}).json()
    agent_a = client.post("/api/v1/agents", json={"name": "agent-a"}).json()
    agent_b = client.post("/api/v1/agents", json={"name": "agent-b"}).json()

    client.post(
        f"/api/v1/agents/{agent_a['id']}/actions",
        json={"action_type": "search", "experiment_id": exp["id"]},
    )
    client.post(
        f"/api/v1/agents/{agent_b['id']}/actions",
        json={"action_type": "move", "experiment_id": exp["id"]},
    )
    # One action without experiment: allowed.
    client.post(
        f"/api/v1/agents/{agent_a['id']}/actions",
        json={"action_type": "idle"},
    )

    exp_actions = client.get(f"/api/v1/experiments/{exp['id']}/actions").json()
    assert exp_actions["total"] == 2

    filtered = client.get(f"/api/v1/actions?experiment_id={exp['id']}").json()
    assert filtered["total"] == 2
    all_actions = client.get("/api/v1/actions").json()
    assert all_actions["total"] == 3


def test_delete_experiment_preserves_actions(client, created_agent):
    exp = client.post("/api/v1/experiments", json={"name": "doomed"}).json()
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "search", "experiment_id": exp["id"]},
    ).json()

    assert client.delete(f"/api/v1/experiments/{exp['id']}").status_code == 204

    # The historical action survives, detached from the experiment.
    response = client.get(f"/api/v1/actions/{action['id']}")
    assert response.status_code == 200
    assert response.json()["experiment_id"] is None


def test_patch_action_cannot_reference_unknown_experiment(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "search"},
    ).json()
    response = client.patch(
        f"/api/v1/actions/{action['id']}", json={"experiment_id": 999}
    )
    assert response.status_code == 404

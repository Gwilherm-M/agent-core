def test_create_action(client, created_agent):
    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={
            "action_type": "web_search",
            "input_data": {"query": "fastapi", "max_results": 5},
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["agent_id"] == created_agent["id"]
    assert data["action_type"] == "web_search"
    assert data["status"] == "started"
    assert data["input_data"] == {"query": "fastapi", "max_results": 5}


def test_create_action_unknown_agent_returns_404(client):
    response = client.post("/api/v1/agents/999/actions", json={"action_type": "search"})
    assert response.status_code == 404


def test_create_action_invalid_payload_returns_422(client, created_agent):
    response = client.post(f"/api/v1/agents/{created_agent['id']}/actions", json={})
    assert response.status_code == 422


def test_list_actions_filters(client, created_agent):
    agent_id = created_agent["id"]
    client.post(f"/api/v1/agents/{agent_id}/actions", json={"action_type": "search"})
    client.post(f"/api/v1/agents/{agent_id}/actions", json={"action_type": "write"})
    other = client.post("/api/v1/agents", json={"name": "other"}).json()
    client.post(f"/api/v1/agents/{other['id']}/actions", json={"action_type": "search"})

    by_type = client.get("/api/v1/actions?action_type=write").json()
    assert by_type["total"] == 1
    assert by_type["items"][0]["action_type"] == "write"

    by_agent = client.get(f"/api/v1/actions?agent_id={agent_id}").json()
    assert by_agent["total"] == 2


def test_update_action_outcome(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={
            "status": "success",
            "output_data": {"result": 42},
            "duration_ms": 128.5,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["output_data"] == {"result": 42}
    assert data["duration_ms"] == 128.5


def test_update_action_failed_with_error(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"status": "failed", "error": "External API timeout"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "failed"


def test_update_action_invalid_status_returns_422(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"status": "unknown-status"},
    )
    assert response.status_code == 422


def test_finalising_action_sets_finished_at_automatically(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()
    assert action["finished_at"] is None

    response = client.patch(
        f"/api/v1/actions/{action['id']}", json={"status": "success"}
    )
    assert response.status_code == 200
    assert response.json()["finished_at"] is not None


def test_finalising_action_keeps_reported_finished_at(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"status": "success", "finished_at": "2025-12-01T10:00:00Z"},
    )
    assert response.status_code == 200
    assert response.json()["finished_at"].startswith("2025-12-01T10:00:00")


def test_finalised_action_is_immutable(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()
    assert client.patch(
        f"/api/v1/actions/{action['id']}", json={"status": "success"}
    ).status_code == 200

    for payload in (
        {"status": "started"},
        {"status": "failed"},
        {"output_data": {"late": True}},
        {"duration_ms": 10},
    ):
        response = client.patch(f"/api/v1/actions/{action['id']}", json=payload)
        assert response.status_code == 409, payload
    assert "finalised" in client.patch(
        f"/api/v1/actions/{action['id']}", json={"status": "started"}
    ).json()["detail"]


def test_failed_action_cannot_become_success(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()
    assert client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"status": "failed", "error": "boom"},
    ).status_code == 200

    response = client.patch(
        f"/api/v1/actions/{action['id']}", json={"status": "success"}
    )
    assert response.status_code == 409


def test_started_action_accepts_metadata_update(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"output_data": {"partial": True}, "correlation_id": "seq-42"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "started"
    assert response.json()["correlation_id"] == "seq-42"


def test_create_action_with_experiment_and_correlation(client, created_agent):
    experiment = client.post(
        "/api/v1/experiments", json={"name": "exp-actions"}
    ).json()

    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={
            "action_type": "search",
            "experiment_id": experiment["id"],
            "correlation_id": "run-1",
            "started_at": "2025-12-01T09:00:00Z",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["experiment_id"] == experiment["id"]
    assert data["correlation_id"] == "run-1"
    assert data["started_at"].startswith("2025-12-01T09:00:00")
    assert data["updated_at"] is None


def test_create_action_unknown_experiment_returns_404(client, created_agent):
    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "search", "experiment_id": 999},
    )
    assert response.status_code == 404


def test_update_action_negative_duration_returns_422(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"duration_ms": -1},
    )
    assert response.status_code == 422


def test_get_action_not_found_returns_404(client):
    assert client.get("/api/v1/actions/999").status_code == 404


def test_delete_action(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "temp"},
    ).json()

    assert client.delete(f"/api/v1/actions/{action['id']}").status_code == 204
    assert client.get(f"/api/v1/actions/{action['id']}").status_code == 404


def test_create_action_deactivated_agent_returns_409(client, created_agent):
    response = client.patch(
        f"/api/v1/agents/{created_agent['id']}", json={"is_active": False}
    )
    assert response.status_code == 200

    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "search"},
    )
    assert response.status_code == 409
    assert "deactivated" in response.json()["detail"]


def test_reactivated_agent_can_create_actions_again(client, created_agent):
    agent_id = created_agent["id"]
    client.patch(f"/api/v1/agents/{agent_id}", json={"is_active": False})
    assert (
        client.post(
            f"/api/v1/agents/{agent_id}/actions", json={"action_type": "search"}
        ).status_code
        == 409
    )

    client.patch(f"/api/v1/agents/{agent_id}", json={"is_active": True})
    response = client.post(
        f"/api/v1/agents/{agent_id}/actions", json={"action_type": "search"}
    )
    assert response.status_code == 201


def test_create_action_without_dates_succeeds(client, created_agent):
    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    )
    assert response.status_code == 201
    assert response.json()["started_at"] is None
    assert response.json()["finished_at"] is None


def test_create_action_with_started_at_only_succeeds(client, created_agent):
    response = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute", "started_at": "2025-12-01T09:00:00Z"},
    )
    assert response.status_code == 201
    assert response.json()["started_at"].startswith("2025-12-01T09:00:00")


def test_update_finished_at_only_while_started_succeeds(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"finished_at": "2025-12-01T10:00:00Z"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "started"
    assert response.json()["finished_at"].startswith("2025-12-01T10:00:00")


def test_update_coherent_dates_succeeds(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={
            "status": "success",
            "started_at": "2025-12-01T09:00:00Z",
            "finished_at": "2025-12-01T09:05:00Z",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["started_at"].startswith("2025-12-01T09:00:00")
    assert data["finished_at"].startswith("2025-12-01T09:05:00")


def test_update_finished_at_before_started_at_returns_422(client, created_agent):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute", "started_at": "2025-12-01T10:00:00Z"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"finished_at": "2025-12-01T09:00:00Z"},
    )
    assert response.status_code == 422
    assert "finished_at" in response.json()["detail"]

    # Nothing must have been persisted.
    stored = client.get(f"/api/v1/actions/{action['id']}").json()
    assert stored["finished_at"] is None


def test_update_started_at_after_existing_finished_at_returns_422(
    client, created_agent
):
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute"},
    ).json()
    assert (
        client.patch(
            f"/api/v1/actions/{action['id']}",
            json={"finished_at": "2025-12-01T10:00:00Z"},
        ).status_code
        == 200
    )

    response = client.patch(
        f"/api/v1/actions/{action['id']}",
        json={"started_at": "2025-12-01T11:00:00Z"},
    )
    assert response.status_code == 422


def test_auto_finished_at_before_reported_started_at_returns_422(
    client, created_agent
):
    # started_at reported in the future (clock skew): the automatically
    # recorded finished_at (now) would be earlier than started_at.
    action = client.post(
        f"/api/v1/agents/{created_agent['id']}/actions",
        json={"action_type": "compute", "started_at": "2999-01-01T00:00:00Z"},
    ).json()

    response = client.patch(
        f"/api/v1/actions/{action['id']}", json={"status": "success"}
    )
    assert response.status_code == 422

    stored = client.get(f"/api/v1/actions/{action['id']}").json()
    assert stored["status"] == "started"
    assert stored["finished_at"] is None

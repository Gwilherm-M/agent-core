def test_create_agent(client):
    response = client.post(
        "/api/v1/agents",
        json={"name": "writer", "description": "Writes content", "agent_type": "generation"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["name"] == "writer"
    assert data["agent_type"] == "generation"
    assert data["created_at"] is not None


def test_create_agent_duplicate_name_returns_409(client):
    payload = {"name": "duplicated"}
    assert client.post("/api/v1/agents", json=payload).status_code == 201
    response = client.post("/api/v1/agents", json=payload)
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_create_agent_invalid_payload_returns_422(client):
    response = client.post("/api/v1/agents", json={"name": ""})
    assert response.status_code == 422


def test_create_agent_missing_name_returns_422(client):
    response = client.post("/api/v1/agents", json={"description": "no name"})
    assert response.status_code == 422


def test_get_agent(client, created_agent):
    response = client.get(f"/api/v1/agents/{created_agent['id']}")
    assert response.status_code == 200
    assert response.json()["name"] == "test-agent"


def test_get_agent_not_found_returns_404(client):
    response = client.get("/api/v1/agents/999")
    assert response.status_code == 404


def test_list_agents(client):
    client.post("/api/v1/agents", json={"name": "a1"})
    client.post("/api/v1/agents", json={"name": "a2"})
    client.post("/api/v1/agents", json={"name": "a3"})

    response = client.get("/api/v1/agents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3

    paginated = client.get("/api/v1/agents?skip=1&limit=1").json()
    assert paginated["total"] == 3
    assert len(paginated["items"]) == 1
    assert paginated["items"][0]["name"] == "a2"


def test_update_agent(client, created_agent):
    response = client.patch(
        f"/api/v1/agents/{created_agent['id']}",
        json={"description": "Updated description"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["description"] == "Updated description"
    assert data["name"] == "test-agent"


def test_update_agent_not_found_returns_404(client):
    response = client.patch("/api/v1/agents/999", json={"name": "ghost"})
    assert response.status_code == 404


def test_delete_agent_with_actions_returns_409(client, created_agent):
    agent_id = created_agent["id"]
    action_response = client.post(
        f"/api/v1/agents/{agent_id}/actions",
        json={"action_type": "search"},
    )
    assert action_response.status_code == 201

    response = client.delete(f"/api/v1/agents/{agent_id}")
    assert response.status_code == 409
    assert "history" in response.json()["detail"]
    # Both the agent and its actions survive.
    assert client.get(f"/api/v1/agents/{agent_id}").status_code == 200
    assert client.get(f"/api/v1/actions/{action_response.json()['id']}").status_code == 200


def test_delete_agent_without_actions_succeeds(client):
    agent = client.post("/api/v1/agents", json={"name": "deletable"}).json()
    assert client.delete(f"/api/v1/agents/{agent['id']}").status_code == 204
    assert client.get(f"/api/v1/agents/{agent['id']}").status_code == 404


def test_agent_is_active_default_and_deactivation(client, created_agent):
    assert created_agent["is_active"] is True

    response = client.patch(
        f"/api/v1/agents/{created_agent['id']}", json={"is_active": False}
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

def test_create_role_returns_role(auth_client):
    resp = auth_client.post("/api/roles", json={
        "title": "Software Engineer Intern",
        "organisation": "Expedia",
        "jd_raw": "We need Python and REST API skills.",
        "priority_tags": ["python", "backend"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Software Engineer Intern"
    assert data["organisation"] == "Expedia"
    assert "id" in data


def test_create_role_requires_auth(client):
    resp = client.post("/api/roles", json={"title": "x", "organisation": "y", "jd_raw": "z"})
    assert resp.status_code == 401


def test_list_roles_empty_for_new_user(auth_client):
    resp = auth_client.get("/api/roles")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_roles_returns_created_roles(auth_client):
    auth_client.post("/api/roles", json={
        "title": "Data Analyst",
        "organisation": "ACME",
        "jd_raw": "SQL and Python required.",
    })
    resp = auth_client.get("/api/roles")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["title"] == "Data Analyst"


def test_list_roles_requires_auth(client):
    resp = client.get("/api/roles")
    assert resp.status_code == 401

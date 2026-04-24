from unittest.mock import patch


GITHUB_RAW = [
    {
        "user_id": "usr-test",
        "name": "my-repo",
        "description": "A Python web scraper that extracts data",
        "url": "https://github.com/testuser/my-repo",
        "language": "Python",
        "languages": ["Python"],
        "topics": ["python", "scraping"],
        "created_at": "2024-01-01T00:00:00Z",
        "pushed_at": "2024-06-01T00:00:00Z",
        "readme": "# My Repo\nA Python scraping tool built with requests and BeautifulSoup.",
        "commit_count": 42,
        "visibility": "public",
    }
]


def test_github_ingest_returns_evidence_list(auth_client):
    with patch("app.api.routers.evidence.fetch_github_repos", return_value=GITHUB_RAW):
        resp = auth_client.post("/api/evidence/ingest/github", json={
            "github_username": "testuser",
            "include_forks": False,
            "max_repos": 10,
        })
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["title"] == "My Repo"
    assert data[0]["source_type"] == "GitHub"
    assert "confidence_score" in data[0]


def test_github_ingest_requires_auth(client):
    resp = client.post("/api/evidence/ingest/github", json={"github_username": "x"})
    assert resp.status_code == 401


def test_manual_ingest_returns_evidence(auth_client):
    resp = auth_client.post("/api/evidence/ingest/manual", json={
        "title": "Built a REST API",
        "description": "Designed and implemented a REST API using Python and FastAPI serving 500 daily users with zero downtime.",
        "skills": ["Python", "REST APIs"],
        "tags": ["backend", "api"],
        "impact": "Served 500 daily users with zero downtime",
        "date_start": "2024-01-01",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Built a REST API"
    assert data["source_type"] == "Manual"
    assert data["impact"] == "Served 500 daily users with zero downtime"


def test_manual_ingest_requires_auth(client):
    resp = client.post("/api/evidence/ingest/manual", json={"title": "x", "description": "y"})
    assert resp.status_code == 401


def test_list_evidence_empty_for_new_user(auth_client):
    resp = auth_client.get("/api/evidence")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_evidence_returns_ingested_items(auth_client):
    auth_client.post("/api/evidence/ingest/manual", json={
        "title": "My Project",
        "description": "A Python data pipeline that processed over ten thousand records and reduced manual work by thirty percent.",
    })
    resp = auth_client.get("/api/evidence")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_evidence_by_id(auth_client):
    ingest = auth_client.post("/api/evidence/ingest/manual", json={
        "title": "Item",
        "description": "A Python tool that automated report generation saving five hours per week for the team.",
    })
    ev_id = ingest.json()["id"]
    resp = auth_client.get(f"/api/evidence/{ev_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == ev_id


def test_get_evidence_not_found_returns_404(auth_client):
    resp = auth_client.get("/api/evidence/nonexistent-id")
    assert resp.status_code == 404

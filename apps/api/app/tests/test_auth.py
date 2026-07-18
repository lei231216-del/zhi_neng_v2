from fastapi.testclient import TestClient

from app.main import app


def test_demo_login_returns_token():
    client = TestClient(app)
    response = client.post("/auth/demo-login", json={"username": "alice"})

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["username"] == "alice"
    assert body["access_token"]


def test_organization_snapshot_returns_seed_users():
    client = TestClient(app)
    response = client.get("/organization/snapshot")

    assert response.status_code == 200
    body = response.json()
    assert body["departments"][0]["name"] == "Product Engineering"
    assert body["users"][0]["username"] == "alice"

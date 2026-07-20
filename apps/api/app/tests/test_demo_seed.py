from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app


def setup_function() -> None:
    reset_database()


def test_demo_seed_route_creates_replayable_workflow_samples_idempotently() -> None:
    client = TestClient(app)

    first_response = client.post("/demo/seed")
    second_response = client.post("/demo/seed")
    workflow_response = client.get("/workflows")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json()["seeded_workflows"] >= 2
    assert second_response.json()["seeded_workflows"] == 0
    assert workflow_response.status_code == 200
    workflows = workflow_response.json()
    assert len(workflows) >= 2
    assert {workflow["status"] for workflow in workflows} >= {
        "awaiting_confirmation",
        "executed",
    }

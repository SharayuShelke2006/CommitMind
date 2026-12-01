import pytest
from fastapi.testclient import TestClient

import backend.database as database
from backend.main import app


@pytest.fixture
def api_client(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "api.db"))
    with TestClient(app) as client:
        yield client


def _sample():
    return {
        "task": "Submit the report",
        "person": "Rahul",
        "deadline": "Friday",
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll submit the report by Friday.",
        "confidence": 0.9,
        "context_required": False
    }


def test_health_and_commitment_query_endpoints(api_client):
    database.save_commitments([_sample()], source="openrouter", model="model-x")

    assert api_client.get("/api/health").json() == {"status": "ok"}
    response = api_client.get(
        "/api/commitments",
        params={"person": "rahul", "status": "pending"}
    )
    assert response.status_code == 200
    assert response.json()[0]["model"] == "model-x"
    assert api_client.get("/api/people").json() == ["Rahul"]
    assert api_client.get("/api/commitments/1").json()["task"] == "Submit the report"
    assert api_client.get("/api/commitments/search", params={"q": "report"}).json()
    assert api_client.get(
        "/api/commitments",
        params={"deadline_type": "with"}
    ).json()[0]["is_pinned"] is False


def test_status_deadline_and_history_endpoints(api_client):
    database.save_commitments([_sample()])

    deadline = api_client.patch(
        "/api/commitments/1/deadline",
        json={"deadline": "Monday", "reason": "Rescheduled"}
    )
    status = api_client.patch(
        "/api/commitments/1/status",
        json={"status": "completed", "reason": "Submitted"}
    )

    assert deadline.status_code == 200
    assert deadline.json()["deadline"] == "Monday"
    assert status.status_code == 200
    history = api_client.get("/api/commitments/1/history").json()
    assert len(history) == 3


def test_pin_completed_and_delete_endpoints(api_client):
    database.save_commitments([_sample()])

    pinned = api_client.patch(
        "/api/commitments/1/pin",
        json={"is_pinned": True}
    )
    assert pinned.status_code == 200
    assert pinned.json()["is_pinned"] is True
    assert api_client.get("/api/commitments/pinned").json()[0]["id"] == 1

    completed = api_client.patch(
        "/api/commitments/1/status",
        json={"status": "completed", "reason": "Submitted"}
    )
    assert completed.status_code == 200
    assert completed.json()["completed_at"]
    assert api_client.get("/api/commitments/completed").json()[0]["id"] == 1

    deleted = api_client.delete("/api/commitments/1")
    assert deleted.status_code == 204
    assert api_client.get("/api/commitments/1").status_code == 404
    assert api_client.get("/api/commitments/1/history").status_code == 404


def test_analytics_endpoint_uses_saved_records(api_client):
    database.save_commitments([_sample()], source="openrouter")

    response = api_client.get("/api/analytics")

    assert response.status_code == 200
    data = response.json()
    assert data["recent_extracted_count"] == 1
    assert len(data["weekly_progress"]) == 7


def test_process_and_upload_validation(api_client):
    valid_chat = api_client.post(
        "/api/process",
        json={
            "chat_text": "30/11/26, 10:30 pm - Rahul: I'll send the report tomorrow.",
            "use_ai": False
        }
    )
    invalid_chat = api_client.post(
        "/api/process",
        json={"chat_text": "not a WhatsApp export", "use_ai": False}
    )
    invalid_file = api_client.post(
        "/api/upload",
        files={"file": ("chat.csv", b"chat", "text/plain")},
        data={"use_ai": "false"}
    )
    valid_file = api_client.post(
        "/api/upload",
        files={
            "file": (
                "chat.txt",
                b"30/11/26, 10:30 pm - Rahul: I'll send the report tomorrow.",
                "text/plain"
            )
        },
        data={"use_ai": "false"}
    )

    assert valid_chat.status_code == 200
    assert valid_chat.json()["message_count"] == 1
    assert valid_chat.json()["extracted_count"] == 0
    assert invalid_chat.status_code == 422
    assert invalid_file.status_code == 415
    assert valid_file.status_code == 200

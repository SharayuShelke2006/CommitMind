import json
import sqlite3
from datetime import date
from types import SimpleNamespace

import pytest

import backend.database as database
from backend.chat_parser import parse_whatsapp_chat
from backend.completion_detector import detect_completion
from backend.lifecycle import (
    detect_cancellation,
    detect_deadline_update,
    mark_overdue_commitments
)
from backend.pipeline import process_chat


@pytest.fixture
def temporary_database(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "test.db"))
    database.init_db()
    return database


def _commitment(
    task="Send the assignment PDF",
    person="Rahul",
    deadline="Tomorrow",
    evidence="I'll send the assignment PDF tomorrow.",
    status="pending"
):
    return {
        "task": task,
        "person": person,
        "deadline": deadline,
        "status": status,
        "commitment_type": "definite",
        "evidence": evidence,
        "confidence": 0.8,
        "context_required": False
    }


def test_parser_supports_timestamp_formats_multiline_empty_and_system():
    chat = (
        "30/11/26, 10:30 pm - Alex: First line\n"
        "continued details\n"
        "[11/30/2026, 22:45] Taylor: \n"
        "2026-12-01, 09:15 - Sam: ISO date and 24-hour time\n"
        "1/12/2026, 9:20 AM - Group notification changed.\n"
    )

    messages = parse_whatsapp_chat(chat)

    assert len(messages) == 4
    assert messages[0]["message"] == "First line\ncontinued details"
    assert messages[1]["sender"] == "Taylor"
    assert messages[1]["message"] == ""
    assert messages[2]["date"] == "2026-12-01"
    assert messages[2]["time"] == "09:15"
    assert messages[3]["sender"] == "System"


def test_migration_adds_columns_and_preserves_legacy_record(
    monkeypatch,
    tmp_path
):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE commitments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT NOT NULL,
            person TEXT NOT NULL,
            deadline TEXT,
            status TEXT DEFAULT 'pending',
            commitment_type TEXT,
            evidence TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        INSERT INTO commitments
            (task, person, status, evidence)
        VALUES ('Legacy task', 'Alex', 'completed', 'I completed it.')
    """)
    conn.commit()
    conn.close()
    monkeypatch.setattr(database, "DB_NAME", str(db_path))

    database.init_db()

    record = database.get_commitment_by_id(1)
    legacy_tuple = database.get_all_commitments()[0]
    assert record["task"] == "Legacy task"
    assert record["status"] == "completed"
    assert record["source"] == "manual"
    assert "model" in record
    assert "updated_at" in record
    assert record["is_pinned"] is False
    assert legacy_tuple[1] == "Legacy task"
    assert legacy_tuple[4] == "completed"
    assert legacy_tuple[10] == "manual"


def test_duplicate_updates_provenance_without_overwriting_commitment(
    temporary_database
):
    temporary_database.save_commitments([_commitment()])
    temporary_database.update_status(1, "completed")

    revised = _commitment(
        task="Send assignment PDF",
        deadline="Do not overwrite this",
        status="pending"
    )
    revised["confidence"] = 0.96
    revised["context_required"] = True
    temporary_database.save_commitments(
        [revised],
        source="openrouter",
        model="actual-model"
    )

    record = temporary_database.get_commitment_by_id(1)
    assert record["status"] == "completed"
    assert record["deadline"] == "Tomorrow"
    assert record["task"] == "Send the assignment PDF"
    assert record["source"] == "openrouter"
    assert record["model"] == "actual-model"
    assert record["confidence"] == 0.96
    assert record["context_required"] == 1
    assert len(temporary_database.get_all_commitments()) == 1


def test_status_and_deadline_updates_write_history(temporary_database):
    temporary_database.save_commitments([_commitment()])
    temporary_database.update_deadline(1, "Friday", reason="Moved to Friday")
    temporary_database.update_status(1, "cancelled", reason="No longer needed")

    entries = temporary_database.get_commitment_history(1)
    assert len(entries) == 3
    assert entries[1]["old_deadline"] == "Tomorrow"
    assert entries[1]["new_deadline"] == "Friday"
    assert entries[2]["old_status"] == "pending"
    assert entries[2]["new_status"] == "cancelled"


def test_pin_filter_delete_and_completed_timestamp(temporary_database):
    temporary_database.save_commitments([_commitment()])
    temporary_database.update_status(1, "completed", reason="Submitted")

    pinned = temporary_database.set_commitment_pinned(1, True)

    assert pinned["is_pinned"] is True
    assert pinned["completed_at"]
    assert temporary_database.list_commitments(is_pinned=True)[0]["id"] == 1
    assert temporary_database.list_commitments(deadline_type="with")
    assert temporary_database.list_commitments(deadline_type="without") == []

    temporary_database.delete_commitment(1)

    assert temporary_database.get_all_commitments() == []
    assert temporary_database.get_commitment_history(1) == []


def test_weekly_analytics_and_recent_extracted_count(temporary_database):
    temporary_database.save_commitments([_commitment()], source="openrouter")

    assert temporary_database.get_recent_extracted_count() == 1
    assert len(temporary_database.get_weekly_progress()) == 7
    assert all(
        {"date", "pending", "completed"} <= entry.keys()
        for entry in temporary_database.get_weekly_progress()
    )


def test_completion_requires_sender_and_rejects_negation(temporary_database):
    temporary_database.save_commitments([_commitment()])

    wrong_sender = detect_completion(
        "I've sent the assignment PDF.",
        "Taylor"
    )
    negated = detect_completion(
        "I haven't sent the assignment PDF yet.",
        "Rahul"
    )
    completed = detect_completion(
        "I've sent it.",
        "Rahul",
        context="Could you send the assignment PDF?"
    )

    assert wrong_sender["success"] is False
    assert negated["success"] is False
    assert completed["success"] is True
    assert temporary_database.get_commitment_by_id(1)["status"] == "completed"


def test_ambiguous_completion_does_not_change_either_record(
    temporary_database
):
    temporary_database.save_commitments([
        _commitment(task="Send project report", evidence="I will send report."),
        _commitment(
            task="Send project slides",
            evidence="I will send slides."
        )
    ])

    result = detect_completion(
        "I've sent the project.",
        "Rahul"
    )

    assert result["success"] is False
    assert [
        temporary_database.get_commitment_by_id(identifier)["status"]
        for identifier in (1, 2)
    ] == ["pending", "pending"]


def test_cancellation_and_deadline_revision_are_tracked(temporary_database):
    temporary_database.save_commitments([_commitment()])

    deadline = detect_deadline_update(
        "Move the assignment PDF deadline to Friday instead.",
        "Rahul"
    )
    cancellation = detect_cancellation(
        "I need to cancel sending the assignment PDF.",
        "Rahul"
    )

    assert deadline["success"] is True
    assert deadline["new_deadline"] == "Friday"
    assert cancellation["success"] is True
    assert temporary_database.get_commitment_by_id(1)["status"] == "cancelled"
    history = temporary_database.get_commitment_history(1)
    assert any(entry["new_deadline"] == "Friday" for entry in history)


def test_overdue_uses_resolvable_relative_deadline(temporary_database):
    temporary_database.save_commitments([_commitment()])
    conn = temporary_database.get_connection()
    try:
        conn.execute(
            "UPDATE commitments SET created_at = ? WHERE id = 1",
            ("2026-11-30 10:00:00",)
        )
        conn.commit()
    finally:
        conn.close()

    changed = mark_overdue_commitments(today=date(2026, 12, 2))

    assert changed == [1]
    assert temporary_database.get_commitment_by_id(1)["status"] == "overdue"


def test_ai_disabled_pipeline_keeps_completion_detection_working(
    temporary_database
):
    temporary_database.save_commitments([_commitment()])
    chat = (
        "30/11/26, 10:30 pm - Rahul: I'll send the assignment PDF tomorrow.\n"
        "30/11/26, 10:35 pm - Rahul: I've sent the assignment PDF."
    )

    records = process_chat(chat, use_ai=False)

    assert records[0][4] == "completed"


def test_extraction_returns_openrouter_metadata_and_validates_fields(
    monkeypatch
):
    from backend import extraction

    commitment = _commitment()
    response_data = {"commitments": [commitment]}
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=json.dumps(response_data))
            )
        ],
        model="actual-openrouter-model"
    )
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **_kwargs: response
            )
        )
    )
    monkeypatch.setattr(extraction, "AI_PROVIDER", "openrouter")
    monkeypatch.setattr(extraction, "get_openrouter_client", lambda: client)

    result = extraction.extract_commitments(
        [{"date": "30/11/26", "time": "10:00 pm", "sender": "Rahul", "message": "I'll send it."}]
    )

    assert result["_metadata"] == {
        "provider": "openrouter",
        "model": "actual-openrouter-model"
    }
    assert "_metadata" not in result["commitments"][0]
    from backend.main import ExtractionResponse

    response_model = ExtractionResponse.model_validate(result)
    assert response_model.model_dump(by_alias=True)["_metadata"]["model"] == (
        "actual-openrouter-model"
    )

    response_data["commitments"][0].pop("confidence")
    response.choices[0].message.content = json.dumps(response_data)
    with pytest.raises(ValueError, match="Missing required"):
        extraction.extract_commitments(
            [{"date": "30/11/26", "time": "10:00 pm", "sender": "Rahul", "message": "I'll send it."}]
        )

    response.choices[0].message.content = "not valid json"
    with pytest.raises(ValueError, match="invalid JSON"):
        extraction.extract_commitments(
            [{"date": "30/11/26", "time": "10:00 pm", "sender": "Rahul", "message": "I'll send it."}]
        )

    response.choices[0].message.content = ""
    with pytest.raises(ValueError, match="empty response"):
        extraction.extract_commitments(
            [{"date": "30/11/26", "time": "10:00 pm", "sender": "Rahul", "message": "I'll send it."}]
        )


def test_openrouter_client_has_bounded_timeout(monkeypatch):
    from backend import extraction

    client_options = {}
    monkeypatch.setattr(extraction, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(
        extraction,
        "OpenAI",
        lambda **options: client_options.update(options)
    )

    extraction.get_openrouter_client()

    assert client_options["timeout"] == 60.0
    assert client_options["max_retries"] == 0


def test_openrouter_timeout_returns_actionable_error(monkeypatch):
    from backend import extraction

    class FakeTimeout(Exception):
        pass

    def raise_timeout(**_kwargs):
        raise FakeTimeout()

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=raise_timeout)
        )
    )
    monkeypatch.setattr(extraction, "AI_PROVIDER", "openrouter")
    monkeypatch.setattr(extraction, "APITimeoutError", FakeTimeout)
    monkeypatch.setattr(extraction, "get_openrouter_client", lambda: client)

    with pytest.raises(RuntimeError, match="did not respond within 60 seconds"):
        extraction.extract_commitments([
            {
                "date": "30/11/26",
                "time": "10:00 pm",
                "sender": "Rahul",
                "message": "I'll send it."
            }
        ])

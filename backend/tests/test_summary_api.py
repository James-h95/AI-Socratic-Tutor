"""Ending a session and the parent summary (LLMs faked)."""

import json
from datetime import timedelta

import pytest

from tests.helpers import FakeAssessor, get, post, reply, send, started_session, verdict
from tutor import llm
from tutor.models import Message, Session

pytestmark = pytest.mark.django_db(transaction=True)

EVIDENCE = "every living thing is made of cells and a cell is the smallest bit that is alive"
WORDING = {
    "headline": "Sam made a great start on cells.",
    "went_well": "Sam explained that every living thing is made of cells.",
    "to_practise": "Next, telling single-celled and many-celled living things apart.",
    "ask_them": "Can you name a living thing that is just one cell?",
}


def play_a_session(monkeypatch):
    """LO1 secured (after an 'only animals' mix-up and three misses), LO2 not started, then stopped."""
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict(attempt="incorrect", misconceptions=["Only animals are made of cells"]),
        verdict(attempt="none"),
        verdict(attempt="incorrect"),
        verdict("secure", EVIDENCE, "correct"),
    ))
    monkeypatch.setattr(llm, "stream_reply", reply("Hmm, why?"))
    for text in ["only animals", "idk", "rocks?", EVIDENCE]:
        send(session_id, text)
    post(f"/api/sessions/{session_id}/end")
    return session_id


def test_end_stops_an_active_session_and_is_safe_twice(monkeypatch):
    session_id = started_session(monkeypatch)

    assert post(f"/api/sessions/{session_id}/end")[0].json() == {"status": "stopped"}
    assert post(f"/api/sessions/{session_id}/end")[0].json() == {"status": "stopped"}
    assert send(session_id, "wait, one more")[0].status_code == 409


def test_end_leaves_a_completed_session_completed(monkeypatch):
    session_id = started_session(monkeypatch)
    Session.objects.filter(id=session_id).update(status="completed")

    assert post(f"/api/sessions/{session_id}/end")[0].json() == {"status": "completed"}


def test_no_summary_while_active(monkeypatch):
    session_id = started_session(monkeypatch)
    assert get(f"/api/sessions/{session_id}/summary")[0].status_code == 409


def test_summary_facts_come_from_the_data(monkeypatch):
    session_id = play_a_session(monkeypatch)
    # Pretend the conversation took 12 minutes.
    first = Message.objects.filter(session_id=session_id).order_by("created_at").first()
    Message.objects.filter(id=first.id).update(created_at=first.created_at - timedelta(minutes=12))
    writer = FakeAssessor(WORDING)
    monkeypatch.setattr(llm, "write_summary", writer)

    data = get(f"/api/sessions/{session_id}/summary")[0].json()

    assert data["status"] == "stopped" and data["student_name"] == "Sam"
    assert data["rookie_available"] is False
    assert data["student_replies"] == 4
    assert data["minutes"] == 12
    assert [(o["id"], o["level"]) for o in data["outcomes"]] == [("LO1", "secure"), ("LO2", "not_yet")]
    assert data["outcomes"][0]["evidence"] == EVIDENCE
    assert data["misconceptions"] == ["Only animals are made of cells"]
    assert data["needed_bigger_hint"] is True
    assert data["text"] == WORDING
    # The model was given the facts, including the student's own words.
    facts = json.loads(writer.calls[0].split("\n", 1)[1])
    assert facts["outcomes"][0]["evidence"] == EVIDENCE


def test_wording_is_written_once_then_reused(monkeypatch):
    session_id = play_a_session(monkeypatch)
    writer = FakeAssessor(WORDING)
    monkeypatch.setattr(llm, "write_summary", writer)

    get(f"/api/sessions/{session_id}/summary")
    second = get(f"/api/sessions/{session_id}/summary")[0].json()

    assert len(writer.calls) == 1
    assert second["text"] == WORDING


def test_facts_still_shown_when_the_wording_fails_and_it_retries_later(monkeypatch):
    session_id = play_a_session(monkeypatch)
    writer = FakeAssessor(llm.LLMError("unavailable", retryable=True), WORDING)
    monkeypatch.setattr(llm, "write_summary", writer)

    first = get(f"/api/sessions/{session_id}/summary")
    assert first[0].status_code == 200
    assert first[0].json()["text"] is None
    assert first[0].json()["outcomes"][0]["level"] == "secure"

    assert get(f"/api/sessions/{session_id}/summary")[0].json()["text"] == WORDING
    assert len(writer.calls) == 2

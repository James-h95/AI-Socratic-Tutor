"""Students, sessions and the streamed tutor turn (LLM faked)."""

import uuid

import pytest

from tests.helpers import FakeLLM, get, parse_sse, post, reply
from tutor import llm, topics
from tutor.models import Message, Student
from tutor.prompts import SESSION_START

pytestmark = pytest.mark.django_db(transaction=True)


def make_student(name="Sam"):
    student_id = str(uuid.uuid4())
    response, _ = post("/api/students", {"id": student_id, "display_name": name})
    assert response.status_code == 200
    return student_id


def make_session(subtopic_id="basic-unit"):
    response, body = post("/api/sessions", {"student_id": make_student(), "subtopic_id": subtopic_id})
    assert response.status_code == 201, body
    return response.json()["id"]


def test_topic_endpoint_hides_misconceptions():
    response, body = get("/api/topic")
    assert response.status_code == 200
    data = response.json()
    assert [s["id"] for s in data["subtopics"]] == ["basic-unit", "structures", "specialised"]
    assert "misconceptions" not in body


def test_same_browser_id_updates_name_instead_of_duplicating():
    student_id = str(uuid.uuid4())
    post("/api/students", {"id": student_id, "display_name": "Sam"})
    response, _ = post("/api/students", {"id": student_id, "display_name": "  Samantha "})

    assert response.json()["display_name"] == "Samantha"
    assert Student.objects.filter(id=student_id).count() == 1


@pytest.mark.parametrize("name", ["", "   ", "x" * 41])
def test_bad_names_rejected(name):
    response, _ = post("/api/students", {"id": str(uuid.uuid4()), "display_name": name})
    assert response.status_code == 422


def test_create_session_validates_subtopic_and_student():
    assert post("/api/sessions", {"student_id": make_student(), "subtopic_id": "nope"})[0].status_code == 422
    assert post("/api/sessions", {"student_id": str(uuid.uuid4()), "subtopic_id": "basic-unit"})[0].status_code == 404


def test_new_session_has_no_messages_and_everything_not_yet():
    session_id = make_session()
    response, _ = get(f"/api/sessions/{session_id}")
    data = response.json()

    assert data["messages"] == []
    assert data["focus_outcome_id"] == "LO1"
    assert [(o["id"], o["level"]) for o in data["outcomes"]] == [("LO1", "not_yet"), ("LO2", "not_yet")]
    assert data["student_name"] == "Sam"


def test_unknown_session_is_404():
    assert get(f"/api/sessions/{uuid.uuid4()}")[0].status_code == 404


def test_opening_question_streams_and_is_saved(monkeypatch):
    fake = reply("Hi Sam! ", "What do you think a cell is?")
    monkeypatch.setattr(llm, "stream_reply", fake)
    session_id = make_session()

    response, body = post(f"/api/sessions/{session_id}/tutor-turn")

    assert response.status_code == 200
    events = parse_sse(body)
    assert [name for name, _ in events] == ["token", "token", "done"]
    system, messages = fake.calls[0]
    assert "start of the session" in system and "Focus on this one now" in system
    assert messages == [{"role": "user", "content": SESSION_START}]

    saved = get(f"/api/sessions/{session_id}")[0].json()["messages"]
    assert [(m["role"], m["status"], m["content"]) for m in saved] == [
        ("tutor", "complete", "Hi Sam! What do you think a cell is?"),
    ]
    assert events[-1][1]["message_id"] == saved[0]["id"]


def test_tutor_cannot_speak_twice_in_a_row(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", reply("Hi!"))
    session_id = make_session()
    post(f"/api/sessions/{session_id}/tutor-turn")

    response, _ = post(f"/api/sessions/{session_id}/tutor-turn")

    assert response.status_code == 409
    assert Message.objects.filter(session_id=session_id).count() == 1


def test_error_mid_stream_saves_partial_and_allows_retry(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", FakeLLM(
        llm.TextDelta("Hi Sam, what do"), error=llm.LLMError("unavailable", retryable=True),
    ))
    session_id = make_session()

    _, body = post(f"/api/sessions/{session_id}/tutor-turn")

    assert [name for name, _ in parse_sse(body)] == ["token", "error"]
    saved = get(f"/api/sessions/{session_id}")[0].json()["messages"]
    assert [(m["status"], m["content"]) for m in saved] == [("partial", "Hi Sam, what do")]

    # Retry: allowed, because a partial reply doesn't count as the tutor's turn.
    monkeypatch.setattr(llm, "stream_reply", reply("Hi Sam! What is a cell?"))
    response, body = post(f"/api/sessions/{session_id}/tutor-turn")
    assert response.status_code == 200
    assert parse_sse(body)[-1][0] == "done"


def test_error_before_any_text_saves_failed(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", FakeLLM(error=llm.LLMError("rate_limited", retryable=True)))
    session_id = make_session()

    _, body = post(f"/api/sessions/{session_id}/tutor-turn")

    error = parse_sse(body)[-1]
    assert error[0] == "error" and error[1]["kind"] == "rate_limited"
    saved = get(f"/api/sessions/{session_id}")[0].json()["messages"]
    assert [(m["status"], m["content"]) for m in saved] == [("failed", "")]


def test_final_refusal_discards_partial_text(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", FakeLLM(
        llm.TextDelta("Unfinished text"), llm.ReplyFinished("refusal", 10, 5),
    ))
    session_id = make_session()

    _, body = post(f"/api/sessions/{session_id}/tutor-turn")

    assert parse_sse(body)[-1][1]["kind"] == "refusal"
    assert Message.objects.filter(session_id=session_id, status="failed", content="").exists()


def test_quick_check_is_offered_for_the_current_goal_but_not_opened(monkeypatch):
    # A goal with an in-chat activity shows that instead (D27); switch them off to test Quick Checks.
    monkeypatch.setattr(topics, "get_chat_activities", lambda outcome_id: [])
    session_id = make_session("structures")

    data = get(f"/api/sessions/{session_id}")[0].json()

    assert data["quick_check"]["question"].startswith("Imagine a cell is a school")  # LO3
    assert data["quick_check_suggested"] is False


def test_no_quick_check_once_the_session_has_ended():
    session_id = make_session()
    post(f"/api/sessions/{session_id}/end")
    assert get(f"/api/sessions/{session_id}")[0].json()["quick_check"] is None

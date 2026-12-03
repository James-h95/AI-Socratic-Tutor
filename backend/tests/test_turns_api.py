"""A full turn: student message -> assessment -> streamed tutor reply (LLMs faked)."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from tests.helpers import FakeAssessor, FakeLLM, get, post, reply, send, started_session, verdict
from tutor import llm, topics
from tutor.models import Message, OutcomeAssessment, Session, Student

pytestmark = pytest.mark.django_db(transaction=True)

GOOD_LO1 = "all living things are made of cells so cells are what life is built from"


def test_reply_is_assessed_then_streamed(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict("partly", "a tiny part of you", "incorrect")))
    tutor = reply("Good start! ", "What is that part made of?")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    response, events = send(session_id, "a tiny part of you")

    assert response.status_code == 200
    assert [name for name, _ in events] == ["assessment", "token", "token", "done"]
    assert events[0][1]["outcomes"][0]["level"] == "partly"
    saved = get(f"/api/sessions/{session_id}")[0].json()["messages"]
    assert [(m["role"], m["content"]) for m in saved][-2:] == [
        ("student", "a tiny part of you"), ("tutor", "Good start! What is that part made of?"),
    ]
    assessment = OutcomeAssessment.objects.get()
    assert assessment.message.role == Message.Role.STUDENT and assessment.outcome_id == "LO1"
    # The tutor saw the student's message
    assert tutor.calls[0][1][-1] == {"role": "user", "content": "a tiny part of you"}


def test_secure_with_real_evidence_moves_focus_on(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict("secure", GOOD_LO1, "correct")))
    tutor = reply("Exactly!")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    _, events = send(session_id, GOOD_LO1)

    data = events[0][1]
    assert data["just_secured"] == "LO1" and data["focus_outcome_id"] == "LO2"
    assert [o["level"] for o in data["outcomes"]] == ["secure", "not_yet"]
    assert data["outcomes"][0]["evidence"] == GOOD_LO1
    system = tutor.calls[0][0]
    assert "has just shown they understand: Explain why cells" in system
    assert "Focus on this one now: Tell unicellular and multicellular" in system


def test_secure_with_made_up_evidence_is_downgraded(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict("secure", "cells are the smallest unit that can carry out all life processes", "correct")
    ))
    monkeypatch.setattr(llm, "stream_reply", reply("Tell me more?"))

    _, events = send(session_id, "yes")

    assert events[0][1]["outcomes"][0]["level"] == "partly"
    assert events[0][1]["focus_outcome_id"] == "LO1"
    saved = OutcomeAssessment.objects.get()
    assert (saved.model_level, saved.level, saved.evidence_accepted) == ("secure", "partly", False)


def test_all_secure_wraps_up_and_completes_the_session(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")  # one outcome: LO5
    evidence = "red blood cells are thin and bendy so they squeeze through tiny blood vessels"
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict("secure", evidence, "correct")))
    tutor = reply("Brilliant work, Sam!")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    _, events = send(session_id, evidence)

    assert events[0][1]["focus_outcome_id"] is None
    assert events[-1] == ("done", events[-1][1]) and events[-1][1]["session_status"] == "completed"
    assert "Wrap up" in tutor.calls[0][0]
    assert Session.objects.get(id=session_id).status == "completed"
    response, _ = send(session_id, "one more thing")
    assert response.status_code == 409


def test_third_miss_in_a_row_asks_for_a_bigger_hint(monkeypatch):
    # LO1's in-chat activity replaces its Quick Check (D27); switch it off to test the Quick Check rule.
    monkeypatch.setattr(topics, "get_chat_activities", lambda outcome_id: [])
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict(attempt="incorrect"), verdict(attempt="none"), verdict(attempt="incorrect"),
        verdict(attempt="correct"), verdict(attempt="incorrect"),
    ))
    systems = []
    quick_checks = []
    for text in ["plants", "idk", "rocks", "living things", "um"]:
        tutor = reply("Hmm?")
        monkeypatch.setattr(llm, "stream_reply", tutor)
        send(session_id, text)
        systems.append(tutor.calls[0][0])
        quick_checks.append(get(f"/api/sessions/{session_id}")[0].json())

    hinted = ["Give one concrete next step" in s for s in systems]
    assert hinted == [False, False, True, False, False]  # 3rd miss triggers; a correct answer resets
    # The quick check is always there for the goal, but only opened for the student on the 3rd miss.
    assert all(state["quick_check"] for state in quick_checks)
    assert [state["quick_check_suggested"] for state in quick_checks] == hinted
    assert [choice["view"] for choice in quick_checks[2]["quick_check"]["choices"]] == ["smooth", "pattern"]


def test_assessor_failure_still_gets_a_reply(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(llm.LLMError("unavailable", retryable=True)))
    monkeypatch.setattr(llm, "stream_reply", reply("What makes you think that?"))

    _, events = send(session_id, "cells are small")

    assert [name for name, _ in events][-1] == "done"
    assert "assessment" not in [name for name, _ in events]
    assert OutcomeAssessment.objects.count() == 0


def test_only_real_misconceptions_are_kept_and_used(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict(
        attempt="incorrect", misconceptions=["Only animals are made of cells", "Cells are made of atoms"],
    )))
    tutor = reply("What about plants?")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    send(session_id, "only animals have cells")

    assert OutcomeAssessment.objects.get().misconceptions_shown == ["Only animals are made of cells"]
    assert 'suggests this misconception: "Only animals are made of cells"' in tutor.calls[0][0]


def test_duplicate_send_and_turn_rules(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict(), verdict()))
    monkeypatch.setattr(llm, "stream_reply", reply("Why?"))
    client_id = str(uuid.uuid4())

    assert send(session_id, "cells", client_id)[0].status_code == 200
    assert send(session_id, "cells", client_id)[0].status_code == 409  # same message again
    assert Message.objects.filter(session_id=session_id, role="student").count() == 1


def test_student_cannot_send_before_the_opening(monkeypatch):
    student_id = str(uuid.uuid4())
    post("/api/students", {"id": student_id, "display_name": "Sam"})
    session_id = post("/api/sessions", {"student_id": student_id, "subtopic_id": "basic-unit"})[0].json()["id"]
    assert send(session_id, "hello")[0].status_code == 409


@pytest.mark.parametrize("text", ["", "   ", "x" * 1001])
def test_empty_or_too_long_message_rejected(monkeypatch, text):
    session_id = started_session(monkeypatch)
    tutor = FakeLLM()
    assessor = FakeAssessor()
    monkeypatch.setattr(llm, "stream_reply", tutor)
    monkeypatch.setattr(llm, "assess", assessor)

    assert send(session_id, text)[0].status_code == 422
    assert not tutor.calls and not assessor.calls
    assert not Message.objects.filter(session_id=session_id, role=Message.Role.STUDENT).exists()


def test_turn_allowance_is_shared_and_expiry_allows_the_draft_to_be_sent(monkeypatch, settings):
    settings.STUDENT_TURNS_PER_MINUTE = 2
    first_session = started_session(monkeypatch)
    student_id = Session.objects.get(id=first_session).student_id
    tutor = reply("What makes you think that?")
    assessor = FakeAssessor(verdict())
    monkeypatch.setattr(llm, "stream_reply", tutor)
    monkeypatch.setattr(llm, "assess", assessor)

    # An invalid turn doesn't consume the second slot, which another session can use.
    assert post(f"/api/sessions/{first_session}/tutor-turn")[0].status_code == 409
    second = post("/api/sessions", {"student_id": str(student_id), "subtopic_id": "structures"})[0].json()["id"]
    assert post(f"/api/sessions/{second}/tutor-turn")[0].status_code == 200

    response, _ = send(first_session, "cells are small")
    assert response.status_code == 429
    assert 1 <= int(response["Retry-After"]) <= 60
    assert not Message.objects.filter(session_id=first_session, role=Message.Role.STUDENT).exists()
    assert not Session.objects.get(id=first_session).reply_started_at
    assert len(tutor.calls) == 1 and not assessor.calls

    third = post("/api/sessions", {"student_id": str(student_id), "subtopic_id": "specialised"})[0].json()["id"]
    assert post(f"/api/sessions/{third}/tutor-turn")[0].status_code == 429
    other_student_session = started_session(monkeypatch)
    assert Message.objects.filter(session_id=other_student_session).count() == 1

    Student.objects.filter(id=student_id).update(turn_window_ends_at=timezone.now() - timedelta(seconds=1))
    monkeypatch.setattr(llm, "stream_reply", tutor)
    response, events = send(first_session, "cells are small")
    assert response.status_code == 200 and events[-1][0] == "done"


def test_failed_replies_count_against_the_allowance(monkeypatch, settings):
    settings.STUDENT_TURNS_PER_MINUTE = 2
    session_id = started_session(monkeypatch)
    tutor = FakeLLM(error=llm.LLMError("overloaded", retryable=True))
    monkeypatch.setattr(llm, "stream_reply", tutor)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict()))
    _, events = send(session_id, "cells are small")

    assert events[-1][0] == "error"
    assert events[-1][1]["message"] == "The tutor is busy right now. Give it a moment, then try again."
    assert post(f"/api/sessions/{session_id}/tutor-turn")[0].status_code == 429
    assert len(tutor.calls) == 1


def test_health_reports_database():
    assert get("/api/health")[0].json()["database"] == "sqlite"

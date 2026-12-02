"""Coming back later: session list, continuing a subtopic, and one reply at a time."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from tests.helpers import FakeAssessor, FakeLLM, get, parse_sse, post, reply, send, started_session, verdict
from tutor import llm
from tutor.models import Message, RookieAttempt, Session

pytestmark = pytest.mark.django_db(transaction=True)


def new_student(name="Sam"):
    student_id = str(uuid.uuid4())
    post("/api/students", {"id": student_id, "display_name": name})
    return student_id


def new_session(student_id, subtopic="basic-unit"):
    response, _ = post("/api/sessions", {"student_id": student_id, "subtopic_id": subtopic})
    return response


# --- Session list -----------------------------------------------------------------


def test_list_shows_only_my_sessions_newest_first_with_progress(monkeypatch):
    me, someone_else = new_student(), new_student("Alex")
    older = new_session(me, "basic-unit").json()["id"]
    newer = new_session(me, "structures").json()["id"]
    new_session(someone_else, "basic-unit")
    Session.objects.filter(id=older).update(updated_at=timezone.now() - timedelta(days=1))
    # Secure LO3 in the newer session
    Session.objects.filter(id=newer).update(status="stopped")
    from tutor.models import OutcomeAssessment
    msg = Message.objects.create(session_id=newer, role="student", content="x")
    OutcomeAssessment.objects.create(session_id=newer, message=msg, outcome_id="LO3", level="secure", model_level="secure")

    items = get(f"/api/students/{me}/sessions")[0].json()

    assert [i["id"] for i in items] == [newer, older]
    assert items[0]["subtopic_title"] == "Cell structures"
    assert (items[0]["status"], items[0]["secure_count"], items[0]["outcome_count"]) == ("stopped", 1, 2)


def test_unknown_student_has_no_sessions():
    assert get(f"/api/students/{uuid.uuid4()}/sessions")[0].json() == []


# --- Continuing a subtopic --------------------------------------------------------


def test_picking_a_subtopic_already_in_progress_continues_it():
    me = new_student()
    first = new_session(me)
    again = new_session(me)

    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["id"] == first.json()["id"]


def test_after_ending_a_new_session_starts_fresh():
    me = new_student()
    first = new_session(me).json()["id"]
    post(f"/api/sessions/{first}/end")

    second = new_session(me)

    assert second.status_code == 201 and second.json()["id"] != first


def test_finished_topic_reopens_best_result_and_keeps_past_attempts():
    me = new_student()
    best = Session.objects.create(student_id=me, subtopic_id="basic-unit", status=Session.Status.COMPLETED)
    Session.objects.filter(id=best.id).update(updated_at=timezone.now() - timedelta(days=1))
    RookieAttempt.objects.create(
        session=best, stage=RookieAttempt.Stage.DONE, teach_quote="My explanation", use_quote="My new example",
    )
    Session.objects.bulk_create(
        Session(student_id=me, subtopic_id="basic-unit", status=Session.Status.STOPPED) for _ in range(20)
    )
    newer = Session.objects.create(student_id=me, subtopic_id="basic-unit", status=Session.Status.COMPLETED)
    unfinished = Session.objects.create(student_id=me, subtopic_id="basic-unit")
    Message.objects.create(session=unfinished, role=Message.Role.TUTOR, content="A question from the earlier attempt")

    reopened = new_session(me)
    assert reopened.status_code == 200 and reopened.json()["id"] == str(best.id)
    assert Session.objects.filter(student_id=me, subtopic_id="basic-unit").count() == 23

    items = {item["id"]: item for item in get(f"/api/students/{me}/sessions")[0].json()}
    assert items[str(best.id)]["preferred"] and items[str(best.id)]["stars"] == 3
    assert not items[str(newer.id)]["preferred"] and not items[str(unfinished.id)]["preferred"]

    url = f"/api/sessions/{unfinished.id}"
    earlier = get(url)[0].json()
    assert earlier["superseded"] and earlier["messages"][0]["content"] == "A question from the earlier attempt"
    assert send(str(unfinished.id), "Can I keep going?")[0].status_code == 409
    assert not unfinished.messages.filter(role=Message.Role.STUDENT).exists()


# --- One reply at a time ------------------------------------------------------------


def lock(session_id, seconds_ago=0):
    Session.objects.filter(id=session_id).update(reply_started_at=timezone.now() - timedelta(seconds=seconds_ago))


def test_second_reply_is_refused_while_one_is_in_progress(monkeypatch):
    session_id = started_session(monkeypatch)
    lock(session_id)  # pretend a reply is streaming right now

    assert get(f"/api/sessions/{session_id}")[0].json()["reply_in_progress"] is True
    assert post(f"/api/sessions/{session_id}/tutor-turn")[0].status_code == 409
    assert send(session_id, "hello?")[0].status_code == 409
    assert Message.objects.filter(session_id=session_id, role="student").count() == 0


def test_a_stale_lock_from_a_crashed_reply_is_ignored(monkeypatch):
    session_id = started_session(monkeypatch)
    lock(session_id, seconds_ago=600)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict()))
    monkeypatch.setattr(llm, "stream_reply", reply("Go on?"))

    assert get(f"/api/sessions/{session_id}")[0].json()["reply_in_progress"] is False
    assert send(session_id, "cells are small")[0].status_code == 200


def test_lock_is_released_after_a_reply_and_after_a_failure(monkeypatch):
    session_id = started_session(monkeypatch)  # the opening already took and released the lock once
    assert Session.objects.get(id=session_id).reply_started_at is None

    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict()))
    monkeypatch.setattr(llm, "stream_reply", FakeLLM(llm.TextDelta("Hm"), error=llm.LLMError("unavailable", True)))
    _, events = send(session_id, "cells")
    assert events[-1][0] == "error"
    assert Session.objects.get(id=session_id).reply_started_at is None

    # ...so the retry can run.
    monkeypatch.setattr(llm, "stream_reply", reply("What makes you say that?"))
    response, body = post(f"/api/sessions/{session_id}/tutor-turn")
    assert response.status_code == 200 and parse_sse(body)[-1][0] == "done"


def test_retry_after_the_reply_was_already_saved_is_refused(monkeypatch):
    """The reload race: the reply finished just before Retry was pressed."""
    session_id = started_session(monkeypatch)  # opening saved, so it's the student's turn

    response, _ = post(f"/api/sessions/{session_id}/tutor-turn")

    assert response.status_code == 409
    assert Message.objects.filter(session_id=session_id, role="tutor").count() == 1
    assert Session.objects.get(id=session_id).reply_started_at is None  # refused requests don't keep the lock


def test_retry_assesses_a_message_that_was_never_assessed(monkeypatch):
    """Reloaded while the assessor ran: the student's message is saved, but has no assessment yet."""
    session_id = started_session(monkeypatch)
    Message.objects.create(session_id=session_id, role="student", content="cells are tiny living blocks")
    assessor = FakeAssessor(verdict("partly", attempt="correct"))
    monkeypatch.setattr(llm, "assess", assessor)
    monkeypatch.setattr(llm, "stream_reply", reply("Good! Tell me more?"))

    response, body = post(f"/api/sessions/{session_id}/tutor-turn")

    events = parse_sse(body)
    assert events[0][0] == "assessment" and events[-1][0] == "done"
    assert len(assessor.calls) == 1


def test_retry_does_not_assess_the_same_message_twice(monkeypatch):
    session_id = started_session(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict()))
    monkeypatch.setattr(llm, "stream_reply", FakeLLM(error=llm.LLMError("unavailable", True)))
    send(session_id, "cells")  # assessed, but the reply failed
    assessor = FakeAssessor()  # would raise IndexError if called
    monkeypatch.setattr(llm, "assess", assessor)
    monkeypatch.setattr(llm, "stream_reply", reply("Why?"))

    _, body = post(f"/api/sessions/{session_id}/tutor-turn")

    assert [name for name, _ in parse_sse(body)] == ["token", "done"]
    assert assessor.calls == []

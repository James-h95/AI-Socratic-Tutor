"""Teach the Rookie: optional challenge after a completed session, stars kept across retries (LLMs faked)."""

import uuid

import pytest

from tests.helpers import FakeAssessor, get, parse_sse, post, reply, started_session
from tutor import llm
from tutor.models import Message, OutcomeAssessment, RookieAttempt, Session
from tutor.prompts import tutor_system_prompt, TurnGuidance
from tutor import topics

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def text_follow_up(monkeypatch):
    """These tests cover Pat's text "Use it" follow-up: the one used when a subtopic has no activity (D26)."""
    monkeypatch.setattr(topics, "get_rookie_activity", lambda subtopic_id: None)

REASON = "plants are living things too and every living thing is made of cells"
APPLIED = "yes a mushroom has cells because it is alive and all living things are made of cells"


def judged(convinced=False, reason="", applied=False, apply_quote="", feedback=""):
    return {"convinced": convinced, "reason_quote": reason, "applied": applied, "apply_quote": apply_quote, "feedback": feedback}


def completed_session(monkeypatch):
    session_id = started_session(monkeypatch)
    Session.objects.filter(id=session_id).update(status="completed")
    return session_id


def start(session_id, monkeypatch, opening="Hi, I'm Rookie! I'm pretty sure only animals are made of cells. Right?"):
    attempt = post(f"/api/sessions/{session_id}/rookie/attempts")[0]
    monkeypatch.setattr(llm, "stream_reply", reply(opening))
    post(f"/api/sessions/{session_id}/rookie/turn")
    return attempt


def teach(session_id, text):
    response, body = post(f"/api/sessions/{session_id}/rookie/messages", {"client_id": str(uuid.uuid4()), "content": text})
    return response, (parse_sse(body) if response.status_code == 200 else body)


def test_rookie_is_locked_until_the_session_is_completed(monkeypatch):
    session_id = started_session(monkeypatch)
    assert post(f"/api/sessions/{session_id}/rookie/attempts")[0].status_code == 409
    assert get(f"/api/sessions/{session_id}/rookie")[0].json()["available"] is False


def test_rookie_believes_a_misconception_the_student_showed(monkeypatch):
    session_id = started_session(monkeypatch)
    msg = Message.objects.create(session_id=session_id, role="student", content="only animals")
    OutcomeAssessment.objects.create(
        session_id=session_id, message=msg, outcome_id="LO2", level="partly", model_level="partly",
        misconceptions_shown=["Bigger organisms have bigger cells"],
    )
    Session.objects.filter(id=session_id).update(status="completed")

    start(session_id, monkeypatch)

    assert RookieAttempt.objects.get().misconception == "Bigger organisms have bigger cells"


def test_teaching_then_applying_earns_stars_two_and_three(monkeypatch):
    session_id = completed_session(monkeypatch)
    start(session_id, monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        judged(convinced=True, reason=REASON, feedback="You linked plants to living things."),
        judged(applied=True, apply_quote=APPLIED, feedback="You used the idea on something new."),
    ))
    rookie = reply("Oh, that makes sense! What about a mushroom?")
    monkeypatch.setattr(llm, "stream_reply", rookie)

    _, events = teach(session_id, REASON)

    assert [name for name, _ in events][0] == "star"
    star = events[0][1]
    assert (star["star"], star["quote"], star["stage"], star["stars"]["count"]) == ("teach", REASON, "apply", 2)
    assert "ask about ONE new example" in rookie.calls[0][0]  # the Rookie now asks a new example

    monkeypatch.setattr(llm, "stream_reply", reply("Thanks, I get it now!"))
    _, events = teach(session_id, APPLIED)

    assert events[0][1]["star"] == "use" and events[0][1]["stars"]["count"] == 3
    assert events[-1][1]["stage"] == "done"
    data = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert data["stars"]["teach"] == {"earned": True, "quote": REASON, "feedback": "You linked plants to living things."}
    assert data["stars"]["use"]["quote"] == APPLIED
    # Finished: no more messages until a new attempt
    assert teach(session_id, "one more thing")[0].status_code == 409


def test_just_saying_wrong_or_echoing_the_rookie_earns_nothing(monkeypatch):
    session_id = completed_session(monkeypatch)
    start(session_id, monkeypatch, opening="I'm sure only animals are made of cells, because plants are just green stuff.")
    # The judge is fooled, but the quote only echoes the Rookie, so the evidence check refuses it.
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(convinced=True, reason="only animals are made of cells because plants are just green stuff")))
    rookie = reply("Hmm, why do you think I'm wrong?")
    monkeypatch.setattr(llm, "stream_reply", rookie)

    _, events = teach(session_id, "no, only animals are made of cells because plants are just green stuff")

    assert "star" not in [name for name, _ in events]
    assert RookieAttempt.objects.get().stage == "convince"
    assert "You are not convinced yet" in rookie.calls[0][0]


def test_retrying_never_loses_a_star(monkeypatch):
    session_id = completed_session(monkeypatch)
    start(session_id, monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(convinced=True, reason=REASON, feedback="Nice.")))
    monkeypatch.setattr(llm, "stream_reply", reply("What about a mushroom?"))
    teach(session_id, REASON)  # star 2 earned

    # Try again: a fresh attempt where the student does worse.
    second = start(session_id, monkeypatch)
    assert second.status_code == 201
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged()))
    monkeypatch.setattr(llm, "stream_reply", reply("Why?"))
    teach(session_id, "idk")

    data = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert data["stars"]["count"] == 2
    assert data["stars"]["teach"]["quote"] == REASON
    assert data["attempt"]["stage"] == "convince"  # the new attempt starts over
    assert RookieAttempt.objects.count() == 2


def test_double_click_on_start_reuses_the_untouched_attempt(monkeypatch):
    session_id = completed_session(monkeypatch)
    first = post(f"/api/sessions/{session_id}/rookie/attempts")[0]
    again = post(f"/api/sessions/{session_id}/rookie/attempts")[0]
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]


def test_stars_show_on_the_session_list_and_the_summary(monkeypatch):
    session_id = completed_session(monkeypatch)
    attempt_id = start(session_id, monkeypatch).json()["id"]
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(convinced=True, reason=REASON, feedback="Nice.")))
    monkeypatch.setattr(llm, "stream_reply", reply("What about a mushroom?"))
    teach(session_id, REASON)
    student_id = str(Session.objects.get(id=session_id).student_id)
    monkeypatch.setattr(llm, "write_summary", FakeAssessor(llm.LLMError("unavailable", True)))  # facts only

    items = get(f"/api/students/{student_id}/sessions")[0].json()
    summary = get(f"/api/sessions/{session_id}/summary")[0].json()

    assert items[0]["stars"] == 2
    assert summary["stars"] == 2
    assert items[0]["rookie_available"] and summary["rookie_available"]
    assert summary["rookie_quote"] == REASON
    assert summary["rookie_misconception"] == "Only animals are made of cells"
    resumed = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert resumed["attempt"]["id"] == attempt_id
    assert resumed["attempt"]["stage"] == "apply"


def test_tutor_prompt_reflects_the_valearnis_findings():
    topic, subtopic = topics.get_topic(), topics.get_subtopic("basic-unit")
    system = tutor_system_prompt(topic, subtopic, subtopic.outcomes[0], "Sam", guidance=TurnGuidance(needs_bigger_hint=True))
    assert "ask ONE smaller question" in system and "Never show a worked solution" in system  # "give me the answer"
    assert "Do not repeat your previous question" in system  # repeated misses change the task
    assert 'avoid filler slang (like "ngl")' in system  # repetitive wording

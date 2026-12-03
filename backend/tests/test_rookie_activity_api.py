"""Teach the Rookie's "Use it" activity (D26): fix Pat's labels on screen AND explain why (LLMs faked)."""

import uuid

import pytest
from pydantic import ValidationError

from tests.helpers import FakeAssessor, get, parse_sse, post, reply, started_session
from tutor import llm, topics
from tutor.models import RookieAttempt, Session

pytestmark = pytest.mark.django_db(transaction=True)

TEACH = "the wall is a stiff layer on the outside that holds the shape and the membrane controls what goes in and out"
EXPLAIN = "the wall has to be the outside one because it is the stiff box around the cell that keeps the onion cell its shape"
PAT_LABELS = {"outer": "Cell membrane", "inner": "Cell wall", "centre": "Nucleus"}
FIXED = {"outer": "Cell wall", "inner": "Cell membrane", "centre": "Nucleus"}


def judged(convinced=False, reason="", applied=False, apply_quote="", feedback=""):
    return {"convinced": convinced, "reason_quote": reason, "applied": applied, "apply_quote": apply_quote, "feedback": feedback}


def send(session_id, text, labels=None):
    payload = {"client_id": str(uuid.uuid4()), "content": text}
    if labels is not None:
        payload["activity_answer"] = labels
    response, body = post(f"/api/sessions/{session_id}/rookie/messages", payload)
    return response, (parse_sse(body) if response.status_code == 200 else body)


def convinced_pat(monkeypatch):
    """A completed Cell structures session where the student has already earned "Teach it"."""
    session_id = started_session(monkeypatch, subtopic="structures")
    Session.objects.filter(id=session_id).update(status="completed")
    post(f"/api/sessions/{session_id}/rookie/attempts")
    monkeypatch.setattr(llm, "stream_reply", reply("Hi, I'm Pat! A cell wall and a membrane are the same thing, right?"))
    post(f"/api/sessions/{session_id}/rookie/turn")
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(convinced=True, reason=TEACH, feedback="Nice.")))
    pat = reply("Oh! So I tried labelling an onion cell. Can you fix my labels?")
    monkeypatch.setattr(llm, "stream_reply", pat)
    _, events = send(session_id, TEACH)
    assert events[0][1]["star"] == "teach"
    return session_id, pat


def test_pat_introduces_the_authored_activity_and_the_answer_stays_on_the_server(monkeypatch):
    session_id, pat = convinced_pat(monkeypatch)

    assert "swapped two labels" in pat.calls[0][0]  # Pat's prompt uses the authored mix-up
    assert "ask about ONE new example" not in pat.calls[0][0]  # not a made-up example
    data = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert data["attempt"]["stage"] == "apply"
    assert (data["topic_title"], data["subtopic_title"]) == ("Cells", "Cell structures")  # shown above the title
    assert get(f"/api/sessions/{session_id}")[0].json()["topic_title"] == "Cells"
    assert data["activity"]["diagram"] == "plant-cell"
    assert data["activity"]["start"] == PAT_LABELS
    assert "answer" not in data["activity"]


def test_right_labels_without_a_reason_earn_nothing(monkeypatch):
    session_id, _ = convinced_pat(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged()))
    pat = reply("Okay, but how do you know?")
    monkeypatch.setattr(llm, "stream_reply", pat)

    _, events = send(session_id, "fixed it", FIXED)

    assert "star" not in [name for name, _ in events]
    assert "all the labels are right" in pat.calls[0][0]
    assert "Don't say whether their labels are right" in pat.calls[0][0]  # no confirming a bare guess (D25)
    data = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert data["stars"]["count"] == 2
    assert data["attempt"]["activity_answer"] == FIXED  # a reload redraws their labels


def test_a_good_reason_with_the_labels_still_wrong_earns_nothing(monkeypatch):
    session_id, _ = convinced_pat(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(applied=True, apply_quote=EXPLAIN)))  # judge fooled
    pat = reply("Hmm, I'm still not sure about my labels.")
    monkeypatch.setattr(llm, "stream_reply", pat)

    _, events = send(session_id, EXPLAIN, PAT_LABELS)

    assert "star" not in [name for name, _ in events]
    assert "some labels are still wrong" in pat.calls[0][0]
    assert RookieAttempt.objects.get().stage == "apply"


def test_right_labels_and_an_explanation_earn_use_it(monkeypatch):
    session_id, _ = convinced_pat(monkeypatch)
    judge = FakeAssessor(judged(applied=True, apply_quote=EXPLAIN, feedback="You used where the wall sits."))
    monkeypatch.setattr(llm, "assess", judge)
    monkeypatch.setattr(llm, "stream_reply", reply("Thanks, I get it now!"))

    _, events = send(session_id, EXPLAIN, FIXED)

    assert events[0][0] == "star"
    assert (events[0][1]["star"], events[0][1]["stars"]["count"]) == ("use", 3)
    assert "Correct labels: The outer layer: Cell wall" in judge.calls[0]
    assert "Right now all the labels are right" in judge.calls[0]
    data = get(f"/api/sessions/{session_id}/rookie")[0].json()
    assert data["attempt"]["stage"] == "done" and data["stars"]["use"]["quote"] == EXPLAIN


def test_a_reason_reused_from_teaching_pat_earlier_earns_nothing(monkeypatch):
    session_id, _ = convinced_pat(monkeypatch)
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(applied=True, apply_quote=TEACH)))

    monkeypatch.setattr(llm, "stream_reply", reply("How do you know?"))
    _, events = send(session_id, "there", FIXED)

    assert "star" not in [name for name, _ in events]


def test_labels_that_dont_match_the_activity_are_rejected(monkeypatch):
    session_id, _ = convinced_pat(monkeypatch)

    made_up = {"outer": "Cell wall", "inner": "Cell wall", "centre": "Nucleus"}
    assert send(session_id, "here", made_up)[0].status_code == 422
    assert send(session_id, "here", {"outer": "Cell wall"})[0].status_code == 422
    assert RookieAttempt.objects.get().activity_answer is None


def test_labels_are_rejected_before_pat_is_convinced(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="structures")
    Session.objects.filter(id=session_id).update(status="completed")
    post(f"/api/sessions/{session_id}/rookie/attempts")
    monkeypatch.setattr(llm, "stream_reply", reply("They're the same thing, right?"))
    post(f"/api/sessions/{session_id}/rookie/turn")

    assert send(session_id, "no", FIXED)[0].status_code == 422


def test_subtopics_without_an_activity_keep_the_text_follow_up(monkeypatch):
    monkeypatch.setattr(topics, "get_rookie_activity", lambda subtopic_id: None)
    session_id, pat = convinced_pat(monkeypatch)

    assert "ask about ONE new example" in pat.calls[0][0]
    assert get(f"/api/sessions/{session_id}/rookie")[0].json()["activity"] is None
    assert send(session_id, "here", FIXED)[0].status_code == 422  # no activity, so no labels


def completed_with_pat_convinced(monkeypatch, subtopic, reason):
    session_id = started_session(monkeypatch, subtopic=subtopic)
    Session.objects.filter(id=session_id).update(status="completed")
    post(f"/api/sessions/{session_id}/rookie/attempts")
    monkeypatch.setattr(llm, "stream_reply", reply("Hi, I'm Pat!"))
    post(f"/api/sessions/{session_id}/rookie/turn")
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(convinced=True, reason=reason, feedback="Nice.")))
    monkeypatch.setattr(llm, "stream_reply", reply("Oh! Can you fix this?"))
    send(session_id, reason)
    return session_id


def test_sorting_activity_picks_one_group_per_living_thing(monkeypatch):
    session_id = completed_with_pat_convinced(
        monkeypatch, "basic-unit", "plants are alive too and every living thing is made of cells, even tiny ones"
    )
    activity = get(f"/api/sessions/{session_id}/rookie")[0].json()["activity"]
    assert activity["mode"] == "choose" and activity["options"] == ["One cell", "Many cells"]
    assert activity["start"] == {"yeast": "Many cells", "onion": "Many cells"}  # Pat put them in the same group

    assert send(session_id, "here", {"yeast": "Three cells", "onion": "Many cells"})[0].status_code == 422
    explain = "yeast is just one cell but that one cell does everything to stay alive, the onion has loads of cells"
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(applied=True, apply_quote=explain, feedback="Yes.")))
    monkeypatch.setattr(llm, "stream_reply", reply("Thanks!"))

    _, events = send(session_id, explain, {"yeast": "One cell", "onion": "Many cells"})

    assert (events[0][1]["star"], events[0][1]["stars"]["count"]) == ("use", 3)


def test_matching_activity_swaps_the_jobs(monkeypatch):
    session_id = completed_with_pat_convinced(
        monkeypatch, "specialised", "cells have different shapes because they do different jobs in the body"
    )
    activity = get(f"/api/sessions/{session_id}/rookie")[0].json()["activity"]
    assert activity["mode"] == "swap"
    explain = "the red blood cell is a squashed disc so it has lots of surface to pick up oxygen"
    monkeypatch.setattr(llm, "assess", FakeAssessor(judged(applied=True, apply_quote=explain, feedback="Yes.")))
    monkeypatch.setattr(llm, "stream_reply", reply("Thanks!"))

    _, events = send(session_id, explain, {"red-blood": "Carries oxygen", "nerve": "Carries messages"})

    assert events[0][1]["star"] == "use"


def test_every_cells_subtopic_has_an_activity():
    for subtopic in topics.get_topic().subtopics:
        assert topics.get_rookie_activity(subtopic.id) is not None, subtopic.id


def test_an_activity_must_start_mixed_up_and_use_the_same_labels():
    slots = [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]
    base = {"pat_says": "x", "question": "y", "slots": slots}
    with pytest.raises(ValidationError, match="start mixed up"):
        topics.RookieActivity(**base, start={"a": "1", "b": "2"}, answer={"a": "1", "b": "2"})
    with pytest.raises(ValidationError, match="same labels"):
        topics.RookieActivity(**base, start={"a": "1", "b": "2"}, answer={"a": "2", "b": "3"})
    with pytest.raises(ValidationError, match="every slot"):
        topics.RookieActivity(**base, start={"a": "1"}, answer={"a": "1"})
    with pytest.raises(ValidationError, match="one of the options"):
        topics.RookieActivity(**base, mode="choose", options=["1", "2"], start={"a": "1", "b": "1"}, answer={"a": "1", "b": "3"})

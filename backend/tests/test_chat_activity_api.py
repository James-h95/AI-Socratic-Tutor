"""In-chat activity (D27): LO1 offers onion and cheek views, and a tap alone never earns progress."""

import uuid

import pytest

from tests.helpers import FakeAssessor, get, parse_sse, post, reply, started_session, verdict
from tutor import llm
from tutor.models import Message, OutcomeAssessment
from tutor.prompts import llm_messages

pytestmark = pytest.mark.django_db(transaction=True)

INVITE = "invite the student to look at a thin slice of onion"
MISCONCEPTION = "Only animals are made of cells"


def send(session_id, text, observation=None):
    payload = {"client_id": str(uuid.uuid4()), "content": text}
    if observation is not None:
        payload["observation"] = observation
    response, body = post(f"/api/sessions/{session_id}/messages", payload)
    return response, (parse_sse(body) if response.status_code == 200 else body)


def turn(monkeypatch, session_id, text, assessed, observation=None):
    """One student turn with a faked assessor verdict; returns the tutor's system prompt."""
    monkeypatch.setattr(llm, "assess", FakeAssessor(assessed))
    tutor = reply("Hmm, what do you think?")
    monkeypatch.setattr(llm, "stream_reply", tutor)
    response, _ = send(session_id, text, observation)
    assert response.status_code == 200
    return tutor.calls[0][0]


def test_available_on_lo1_without_any_recommendation(monkeypatch):
    session_id = started_session(monkeypatch)  # basic-unit: LO1 first

    state = get(f"/api/sessions/{session_id}")[0].json()

    assert state["focus_outcome_id"] == "LO1"
    assert state["activity"]["label"] == "Look at the onion"
    assert [f["id"] for f in state["activity"]["features"]] == ["box", "lines", "dot"]
    assert "description" not in state["activity"] and "recommend_when_misconception" not in state["activity"]
    assert state["quick_check"] is None  # replaces LO1's onion Quick Check, so it isn't offered twice


def test_not_available_on_other_goals(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="structures")
    state = get(f"/api/sessions/{session_id}")[0].json()
    assert state["activity"] is None and state["quick_check"] is not None


def test_tutor_recommends_it_once_when_the_misconception_shows(monkeypatch):
    session_id = started_session(monkeypatch)

    first = turn(monkeypatch, session_id, "only animals have cells",
                 verdict(attempt="incorrect", misconceptions=[MISCONCEPTION]))
    second = turn(monkeypatch, session_id, "plants are just green stuff",
                  verdict(attempt="incorrect", misconceptions=[MISCONCEPTION]))

    assert INVITE in first and INVITE not in second  # once per session
    tutor_messages = Message.objects.filter(session_id=session_id, role="tutor").order_by("id")
    assert [m.activity for m in tutor_messages] == ["", "onion-slice", ""]
    shown = get(f"/api/sessions/{session_id}")[0].json()["messages"]
    assert shown[2]["activity"] == "onion-slice"  # the button can be restored under that message after a reload


def test_tutor_recommends_it_after_two_misses_in_a_row(monkeypatch):
    session_id = started_session(monkeypatch)

    first = turn(monkeypatch, session_id, "idk", verdict(attempt="none"))
    second = turn(monkeypatch, session_id, "rocks?", verdict(attempt="incorrect"))

    assert INVITE not in first and INVITE in second


def test_observation_shapes_the_next_reply_without_a_recommendation(monkeypatch):
    session_id = started_session(monkeypatch)

    system = turn(monkeypatch, session_id, "they look like little bricks all stuck together",
                  verdict(attempt="correct"), observation="lines")

    assert 'tapped: "the lines between the boxes"' in system
    assert "Respond to that specific observation" in system
    saved = Message.objects.get(session_id=session_id, role="student")
    assert (saved.activity, saved.observation) == ("onion-slice", "the lines between the boxes")
    history = list(Message.objects.filter(session_id=session_id).order_by("id"))
    assert "[Looked at the picture with the tutor and tapped: the lines between the boxes]" in llm_messages(history)[-2]["content"]
    student = get(f"/api/sessions/{session_id}")[0].json()["messages"][1]
    assert student["observation"] == "the lines between the boxes"


def test_comparison_follows_the_onion_and_both_stay_reviewable_after_advancing(monkeypatch):
    session_id = started_session(monkeypatch)
    session_path = f"/api/sessions/{session_id}"

    system = turn(monkeypatch, session_id, "They remind me of bricks lined up together.",
                  verdict(attempt="correct"), observation="box")
    assert "use their observation to lead into the invitation" in system
    assert "compare the onion with a sample from the inside of a human cheek" in system
    state = get(session_path)[0].json()
    assert state["activity"]["id"] == "onion-and-cheek"
    assert state["activity"]["look_for"].startswith("Pick one detail")
    assert all(feature["follow_up"] for feature in state["activity"]["features"])
    assert state["messages"][-1]["activity"] == "onion-and-cheek"
    assert [a["id"] for a in state["reviewed_activities"]] == ["onion-slice"]
    assert send(session_id, "I picked a box", observation="box")[0].status_code == 422

    explanation = "Both samples are made up of cells even though the individual cells have different shapes."
    system = turn(monkeypatch, session_id, explanation,
                  verdict(level="secure", evidence=explanation, attempt="correct"), observation="shapes")
    assert 'tapped: "the different shapes"' in system
    state = get(session_path)[0].json()
    assert state["focus_outcome_id"] == "LO2"
    assert state["activity"] is None and state["quick_check"] is not None
    assert state["messages"][-2]["activity"] == "onion-and-cheek"
    assert [a["id"] for a in state["reviewed_activities"]] == ["onion-slice", "onion-and-cheek"]


def test_a_tap_alone_never_makes_a_goal_secure(monkeypatch):
    session_id = started_session(monkeypatch)
    # The judge is fooled into quoting the tapped feature, but the student never wrote it.
    assessor = FakeAssessor(verdict(level="secure", evidence="the lines between the boxes", attempt="correct"))
    monkeypatch.setattr(llm, "assess", assessor)
    monkeypatch.setattr(llm, "stream_reply", reply("What could those be?"))

    send(session_id, "i see stuff", observation="lines")

    assert 'They also tapped "the lines between the boxes" in a picture' in assessor.calls[0]
    assessment = OutcomeAssessment.objects.get()
    assert (assessment.model_level, assessment.level) == ("secure", "partly")


def test_invalid_observations_are_rejected(monkeypatch):
    session_id = started_session(monkeypatch)
    assert send(session_id, "hi", observation="sparkles")[0].status_code == 422

    other = started_session(monkeypatch, subtopic="structures")  # no activity on this goal
    assert send(other, "hi", observation="lines")[0].status_code == 422
    assert not Message.objects.filter(role="student").exists()

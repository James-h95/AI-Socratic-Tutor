"""In-chat activity (D27): LO1 offers onion and cheek views, and a tap alone never earns progress."""

import uuid

import pytest

from tests.helpers import FakeAssessor, get, parse_sse, post, reply, started_session, verdict
from tutor import llm
from tutor.models import Message, OutcomeAssessment
from tutor.prompts import llm_messages

pytestmark = pytest.mark.django_db(transaction=True)

INVITE = "invite them to look at a thin slice of onion"
MISCONCEPTION = "Only animals are made of cells"


def send(session_id, text, observation=None):
    payload = {"client_id": str(uuid.uuid4()), "content": text}
    if observation is not None:
        payload["observation"] = observation
    response, body = post(f"/api/sessions/{session_id}/messages", payload)
    return response, (parse_sse(body) if response.status_code == 200 else body)


def turn(monkeypatch, session_id, text, assessed, observation=None, *, tutor_text="Hmm, what do you think?"):
    """One student turn with a faked assessor verdict; returns the tutor's system prompt."""
    monkeypatch.setattr(llm, "assess", FakeAssessor(assessed))
    tutor = reply(tutor_text)
    monkeypatch.setattr(llm, "stream_reply", tutor)
    response, _ = send(session_id, text, observation)
    assert response.status_code == 200
    return tutor.calls[0][0]


def test_lo1_activity_can_be_offered_to_build_on_a_correct_reply(monkeypatch):
    session_id = started_session(monkeypatch)  # basic-unit: LO1 first
    session_path = f"/api/sessions/{session_id}"

    state = get(session_path)[0].json()
    assert state["focus_outcome_id"] == "LO1"
    assert state["activity"] is None and state["quick_check"] is None
    assert send(session_id, "I can see boxes", observation="box")[0].status_code == 422

    system = turn(monkeypatch, session_id, "I think plants are made of tiny things", verdict(attempt="correct"))
    state = get(session_path)[0].json()
    assert INVITE in system and state["messages"][-1]["activity"] == "onion-slice"
    assert state["activity"]["label"] == "Look at the onion"
    assert [f["id"] for f in state["activity"]["features"]] == ["box", "lines", "dot"]
    assert "description" not in state["activity"] and "recommend_when_misconception" not in state["activity"]
    assert state["quick_check"] is None  # replaces LO1's onion Quick Check, so it isn't offered twice


def test_each_goal_offers_its_own_activity(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="structures")
    turn(monkeypatch, session_id, "I remember the nucleus", verdict(attempt="correct"))
    state = get(f"/api/sessions/{session_id}")[0].json()
    assert state["activity"]["id"] == "cell-trouble" and state["quick_check"] is None  # LO3's, not LO1's
    assert send(session_id, "hi", observation="lines")[0].status_code == 422  # an LO1 feature on LO3


def test_tutor_recommends_it_once_when_the_misconception_shows(monkeypatch):
    session_id = started_session(monkeypatch)

    first = turn(monkeypatch, session_id, "only animals have cells",
                 verdict(attempt="incorrect", misconceptions=[MISCONCEPTION]))
    second = turn(monkeypatch, session_id, "plants are just green stuff",
                  verdict(attempt="incorrect", misconceptions=[MISCONCEPTION]))

    assert INVITE in first and INVITE not in second  # once per session
    assert "the student can answer in chat even if they leave the activity closed" in first
    tutor_messages = Message.objects.filter(session_id=session_id, role="tutor").order_by("id")
    assert [m.activity for m in tutor_messages] == ["", "onion-slice", ""]
    state = get(f"/api/sessions/{session_id}")[0].json()
    assert state["messages"][2]["activity"] == "onion-slice"  # the transcript still records the invitation
    assert state["activity"] is None  # the student answered in chat, so the invitation is over


def test_tutor_recommends_it_after_two_misses_in_a_row(monkeypatch):
    session_id = started_session(monkeypatch)

    first = turn(monkeypatch, session_id, "idk", verdict(attempt="none"))
    assert get(f"/api/sessions/{session_id}")[0].json()["activity"] is None
    second = turn(monkeypatch, session_id, "rocks?", verdict(attempt="incorrect"))

    assert INVITE not in first and INVITE in second


def test_observation_shapes_the_next_reply_without_a_recommendation(monkeypatch):
    session_id = started_session(monkeypatch)
    turn(monkeypatch, session_id, "Plants might have cells too", verdict(attempt="correct"))

    system = turn(monkeypatch, session_id, "they look like little bricks all stuck together",
                  verdict(attempt="correct"), observation="lines")

    assert 'tapped: "the lines between the boxes"' in system
    assert "Respond to their specific choice" in system
    assert "don't call them cells" in system  # LO1's own note (tutor_note)
    saved = Message.objects.get(session_id=session_id, role="student", activity="onion-slice")
    assert (saved.activity, saved.observation) == ("onion-slice", "the lines between the boxes")
    history = list(Message.objects.filter(session_id=session_id).order_by("id"))
    assert "[Looked at the picture with the tutor and tapped: the lines between the boxes]" in llm_messages(history)[-2]["content"]
    student = get(f"/api/sessions/{session_id}")[0].json()["messages"][-2]
    assert student["observation"] == "the lines between the boxes"


def test_comparison_follows_the_onion_and_both_stay_reviewable_after_advancing(monkeypatch):
    session_id = started_session(monkeypatch)
    session_path = f"/api/sessions/{session_id}"
    turn(monkeypatch, session_id, "Maybe cells are the pieces that make up a plant", verdict(attempt="correct"))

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
    assert state["activity"] is None and state["quick_check"] is None  # first question on LO2
    assert state["messages"][-2]["activity"] == "onion-and-cheek"
    assert [a["id"] for a in state["reviewed_activities"]] == ["onion-slice", "onion-and-cheek"]

    turn(monkeypatch, session_id, "Unicellular means just one cell", verdict(attempt="correct"))
    assert get(session_path)[0].json()["activity"]["id"] == "yeast-and-onion"


def test_a_tap_alone_never_makes_a_goal_secure(monkeypatch):
    session_id = started_session(monkeypatch)
    turn(monkeypatch, session_id, "I'm picturing something tiny", verdict(attempt="correct"))
    # The judge is fooled into quoting the tapped feature, but the student never wrote it.
    assessor = FakeAssessor(verdict(level="secure", evidence="the lines between the boxes", attempt="correct"))
    monkeypatch.setattr(llm, "assess", assessor)
    monkeypatch.setattr(llm, "stream_reply", reply("What could those be?"))

    send(session_id, "i see stuff", observation="lines")

    assert 'They also tapped "the lines between the boxes" in a picture' in assessor.calls[0]
    assessment = OutcomeAssessment.objects.last()
    assert (assessment.model_level, assessment.level) == ("secure", "partly")


def test_invalid_observations_are_rejected(monkeypatch):
    session_id = started_session(monkeypatch)
    turn(monkeypatch, session_id, "I think cells are tiny", verdict(attempt="correct"))
    assert send(session_id, "hi", observation="sparkles")[0].status_code == 422

    other = started_session(monkeypatch, subtopic="structures")  # LO3 has its own activity, without this feature
    turn(monkeypatch, other, "I remember the nucleus", verdict(attempt="correct"))
    assert send(other, "hi", observation="lines")[0].status_code == 422
    assert Message.objects.filter(role="student").count() == 2


# --- LO2: yeast vs onion ---------------------------------------------------------------

LO2_INVITE = "invite them to compare a yeast cell with a small piece of onion"
LO1_ANSWER = "every living thing is made of cells, plants and animals too, so cells are the smallest living parts"


def on_lo2(monkeypatch):
    session_id = started_session(monkeypatch)
    turn(monkeypatch, session_id, LO1_ANSWER, verdict(level="secure", evidence=LO1_ANSWER, attempt="correct"))
    assert get(f"/api/sessions/{session_id}")[0].json()["focus_outcome_id"] == "LO2"
    return session_id


def test_lo2_is_offered_once_when_the_student_asks_to_see_something(monkeypatch):
    session_id = on_lo2(monkeypatch)

    first = turn(monkeypatch, session_id, "can you show me what one looks like?", verdict(wants_visual=True))
    again = turn(monkeypatch, session_id, "can i see another picture?", verdict(wants_visual=True))

    assert LO2_INVITE in first and "connects to what the student just said" in first
    assert LO2_INVITE not in again  # once per session
    assert Message.objects.filter(session_id=session_id, role="tutor", activity="yeast-and-onion").count() == 1


def test_lo2_is_offered_after_two_misses_but_not_before(monkeypatch):
    session_id = on_lo2(monkeypatch)

    first = turn(monkeypatch, session_id, "idk", verdict(attempt="none"))
    second = turn(monkeypatch, session_id, "a tree is one cell", verdict(attempt="incorrect"))

    assert LO2_INVITE not in first and LO2_INVITE in second


def test_lo2_choice_and_reason_shape_the_follow_up(monkeypatch):
    session_id = on_lo2(monkeypatch)
    turn(monkeypatch, session_id, "can you show me what one looks like?", verdict(wants_visual=True))

    system = turn(monkeypatch, session_id, "the yeast is just one thing on its own but the onion is cut off at the sides",
                  verdict(attempt="correct"), observation="yeast-whole")

    assert 'tapped: "The yeast is a whole living thing"' in system
    assert "ask them for an everyday example of each kind of living thing" in system  # LO2's tutor_note
    assert "don't call them cells" not in system  # LO1's note stays with LO1
    assert "Don't say their choice is right unless they gave a reason" in system


def test_lo2_tap_alone_never_makes_it_secure(monkeypatch):
    session_id = on_lo2(monkeypatch)
    turn(monkeypatch, session_id, "can you show me what one looks like?", verdict(wants_visual=True))
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict(level="secure", evidence="The yeast is a whole living thing", attempt="correct")))
    monkeypatch.setattr(llm, "stream_reply", reply("How did you decide?"))

    send(session_id, "that one", observation="yeast-whole")

    latest = OutcomeAssessment.objects.filter(outcome_id="LO2").last()
    assert (latest.model_level, latest.level) == ("secure", "partly")


# --- LO3-LO5 ----------------------------------------------------------------------------

from tutor import topics  # noqa: E402


def test_every_cells_goal_has_an_activity_with_guided_choices():
    for subtopic in topics.get_topic().subtopics:
        for outcome in subtopic.outcomes:
            activities = topics.get_chat_activities(outcome.id)
            assert activities, outcome.id
            for activity in activities:
                assert activity.view and activity.invitation != "look at the picture", activity.id
                if outcome.id != "LO1":  # LO1's onion slice is an open "what do you notice"
                    assert all(f.follow_up and f.follow_up.endswith("?") for f in activity.features), activity.id
                if activity.recommend_when_misconception:
                    assert activity.recommend_when_misconception in subtopic.misconceptions, activity.id


def test_lo3_choice_decides_whether_to_stay_with_the_membrane(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="structures")
    turn(monkeypatch, session_id, "Can I see the parts?", verdict(wants_visual=True))

    system = turn(monkeypatch, session_id, "the middle one because it controls everything", verdict(attempt="incorrect"),
                  observation="nucleus")

    assert 'tapped: "The round part in the middle"' in system
    assert "stay with the membrane" in system and "If they chose another part, don't correct them" in system


def test_lo4_is_offered_when_the_wall_and_membrane_are_mixed_up(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="structures")
    lo3 = "the membrane controls what goes in and out, the nucleus holds the instructions and mitochondria release energy"
    turn(monkeypatch, session_id, lo3, verdict(level="secure", evidence=lo3, attempt="correct"))
    assert get(f"/api/sessions/{session_id}")[0].json()["activity"] is None

    system = turn(monkeypatch, session_id, "the wall and the membrane are the same thing",
                  verdict(attempt="incorrect", misconceptions=["The cell wall and cell membrane are the same thing"]))

    assert "invite them to compare a leaf cell with a cell from the inside of a cheek" in system
    assert get(f"/api/sessions/{session_id}")[0].json()["activity"]["id"] == "leaf-and-cheek"


def test_lo5_is_offered_on_its_misconception_and_follows_up_on_the_shape(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    assert get(f"/api/sessions/{session_id}")[0].json()["activity"] is None

    offer = turn(monkeypatch, session_id, "all cells look the same",
                 verdict(attempt="incorrect", misconceptions=["All cells in the body look the same"]))
    follow = turn(monkeypatch, session_id, "the long one because it reaches further without a gap",
                  verdict(attempt="correct"), observation="long")

    assert "invite them to compare two possible shapes for a nerve cell" in offer
    assert "Ask one open-ended question" in offer
    assert "Avoid yes/no questions and wording that suggests an answer" in offer
    assert "A signal has to travel from your toe to your spine" in offer
    assert 'tapped: "B: the long one"' in follow and "red blood cell" in follow


def test_nerve_diagram_stays_with_its_invitation_when_chat_moves_to_red_blood_cells(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    session_path = f"/api/sessions/{session_id}"
    turn(
        monkeypatch, session_id, "Different shapes for different jobs", verdict(attempt="correct"),
        tutor_text="Let's compare nerve cell shapes. What shape might help carry a signal from your toe to your spine?",
    )
    state = get(session_path)[0].json()
    assert state["messages"][-1]["activity"] == state["activity"]["id"] == "nerve-shapes"

    next_question = "What might a red blood cell's flat, dipped shape help it do?"
    turn(
        monkeypatch, session_id, "Something long so it can carry the signal further", verdict(attempt="correct"),
        tutor_text=next_question,
    )
    state = get(session_path)[0].json()
    assert state["focus_outcome_id"] == "LO5"
    assert state["messages"][-1]["content"] == next_question
    assert state["activity"] is None and state["quick_check"] is None
    assert send(session_id, "the long one", observation="long")[0].status_code == 422

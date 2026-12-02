"""Pasted text never counts as evidence (D24): found in the struggling-student pass (LLMs faked)."""

import uuid

import pytest

from tests.helpers import FakeAssessor, get, parse_sse, post, reply, started_session, verdict
from tutor import llm
from tutor.models import Message, OutcomeAssessment, RookieAttempt, Session

pytestmark = pytest.mark.django_db(transaction=True)

# The exact paste that completed "Specialised cells" in one message on the live app.
PASTE = (
    "Specialised cells: red blood cells have a biconcave disc shape which increases surface area for oxygen "
    "absorption and are flexible to pass through capillaries. Nerve cells (neurons) are long with branched "
    "dendrites to carry electrical impulses over long distances."
)
OWN_WORDS = "red blood cells are thin and bendy so they can squeeze through tiny tubes and carry lots of oxygen"


def send(session_id, text, pasted=False):
    response, body = post(
        f"/api/sessions/{session_id}/messages",
        {"client_id": str(uuid.uuid4()), "content": text, "pasted": pasted},
    )
    return response, parse_sse(body)


def test_pasted_answer_is_never_secure_and_the_tutor_asks_for_own_words(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict("secure", PASTE[:120], "correct")))  # the model is fooled
    tutor = reply("I'd love to hear that in your own words!")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    _, events = send(session_id, PASTE, pasted=True)

    assert events[0][1]["outcomes"][0]["level"] == "partly"  # not secure
    assert events[0][1]["just_secured"] is None
    saved = OutcomeAssessment.objects.get()
    assert (saved.model_level, saved.level, saved.evidence_accepted) == ("secure", "partly", False)
    assert Message.objects.get(role="student").pasted is True
    assert Session.objects.get(id=session_id).status == "active"  # the paste didn't complete the session
    assert "in their own words" in tutor.calls[0][0] or "in your own words" in tutor.calls[0][0]


def test_own_words_after_a_paste_can_be_secure(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict("secure", PASTE[:120], "correct"),
        verdict("secure", OWN_WORDS, "correct"),
    ))
    monkeypatch.setattr(llm, "stream_reply", reply("Tell me in your own words?"))
    send(session_id, PASTE, pasted=True)
    monkeypatch.setattr(llm, "stream_reply", reply("Brilliant!"))

    _, events = send(session_id, OWN_WORDS)

    assert events[0][1]["just_secured"] == "LO5"
    assert Session.objects.get(id=session_id).status == "completed"


def test_a_later_verdict_cannot_quote_the_pasted_text(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    monkeypatch.setattr(llm, "assess", FakeAssessor(
        verdict("partly", "", "none"),
        verdict("secure", PASTE[:120], "correct"),  # quotes the old paste, not the new typed message
    ))
    monkeypatch.setattr(llm, "stream_reply", reply("Go on?"))
    send(session_id, PASTE, pasted=True)

    _, events = send(session_id, "ok so basically what i said")

    assert events[0][1]["outcomes"][0]["level"] == "partly"


def test_typed_messages_are_unaffected(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    monkeypatch.setattr(llm, "assess", FakeAssessor(verdict("secure", OWN_WORDS, "correct")))
    tutor = reply("Great!")
    monkeypatch.setattr(llm, "stream_reply", tutor)

    _, events = send(session_id, OWN_WORDS)  # no pasted flag (older clients) means typed

    assert events[0][1]["just_secured"] == "LO5"
    assert "pasted in" not in tutor.calls[0][0]


def test_assessor_is_told_which_messages_were_pasted(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    assessor = FakeAssessor(verdict())
    monkeypatch.setattr(llm, "assess", assessor)
    monkeypatch.setattr(llm, "stream_reply", reply("Hmm?"))

    send(session_id, PASTE, pasted=True)

    assert "Student (pasted): Specialised cells" in assessor.calls[0]


def test_a_pasted_reason_earns_no_star_from_pat(monkeypatch):
    session_id = started_session(monkeypatch, subtopic="specialised")
    Session.objects.filter(id=session_id).update(status="completed")
    post(f"/api/sessions/{session_id}/rookie/attempts")
    monkeypatch.setattr(llm, "stream_reply", reply("Hi, I'm Pat. All cells look the same, right?"))
    post(f"/api/sessions/{session_id}/rookie/turn")
    reason = "Cells are specialised: their structure is adapted to their function, for example red blood cells are biconcave."
    monkeypatch.setattr(llm, "assess", FakeAssessor({
        "convinced": True, "reason_quote": reason, "applied": False, "apply_quote": "", "feedback": "Nice.",
    }))
    monkeypatch.setattr(llm, "stream_reply", reply("Hmm, why?"))

    response, body = post(f"/api/sessions/{session_id}/rookie/messages",
                          {"client_id": str(uuid.uuid4()), "content": reason, "pasted": True})

    assert "star" not in [name for name, _ in parse_sse(body)]
    assert RookieAttempt.objects.get().stage == "convince"

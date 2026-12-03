import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from tutor import topics

FIXTURE = Path(__file__).parent / "fixtures" / "other-topic.json"


@pytest.fixture
def topic_file(settings):
    """Point TOPIC_FILE somewhere else for one test, then restore the cache."""
    def use(path):
        settings.TOPIC_FILE = path
        topics.get_topic.cache_clear()
    yield use
    topics.get_topic.cache_clear()


def test_real_topic_file_loads():
    topic = topics.get_topic()
    assert topic.topic == "Cells"
    assert [s.id for s in topic.subtopics] == ["basic-unit", "structures", "specialised"]
    assert sum(len(s.outcomes) for s in topic.subtopics) == 5


def test_works_with_any_topic_file_of_the_same_shape(topic_file):
    topic_file(FIXTURE)
    subtopic = topics.get_subtopic("push-pull")
    assert topics.get_topic().topic == "Forces"
    assert subtopic.misconceptions == ["A moving object always needs a force to keep moving"]
    assert topics.get_subtopic("basic-unit") is None
    assert topics.get_quick_check("LO1") is None  # another topic doesn't inherit the Cells exercise
    assert topics.get_rookie_activity("structures") is None
    assert topics.get_chat_activities("LO1") == []


def test_duplicate_outcome_ids_are_rejected(topic_file, tmp_path):
    data = json.loads(FIXTURE.read_text())
    data["subtopics"][0]["outcomes"][1]["id"] = "F1"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data))
    topic_file(bad)
    with pytest.raises(ValidationError, match="duplicate outcome id"):
        topics.get_topic()


def test_target_outcome_is_first_not_secure():
    subtopic = topics.get_subtopic("basic-unit")
    assert topics.target_outcome(subtopic, set()).id == "LO1"
    assert topics.target_outcome(subtopic, {"LO1"}).id == "LO2"
    assert topics.target_outcome(subtopic, {"LO2"}).id == "LO1"
    assert topics.target_outcome(subtopic, {"LO1", "LO2"}) is None


def test_every_cells_outcome_has_a_quick_check_with_question_follow_ups():
    for subtopic in topics.get_topic().subtopics:
        for outcome in subtopic.outcomes:
            check = topics.get_quick_check(outcome.id)
            assert check is not None, outcome.id
            assert len(check.choices) >= 2
            # Follow-ups guide with a question; they never just state the answer.
            assert all(choice.follow_up.rstrip().endswith("?") for choice in check.choices), outcome.id


def test_quick_checks_for_any_topic_need_no_picture(topic_file, tmp_path):
    topic = tmp_path / "forces.json"
    topic.write_text(FIXTURE.read_text())
    (tmp_path / "forces.quick-checks.json").write_text(json.dumps({
        "F1": {"question": "Which is a force?", "choices": [
            {"label": "A push", "follow_up": "What does a push change?"},
            {"label": "A colour", "follow_up": "Can a colour make something move?", "view": "rainbow"},
        ]},
    }))
    topic_file(topic)

    check = topics.get_quick_check("F1")

    assert [c.view for c in check.choices] == [None, "rainbow"]  # unknown hints are allowed; the UI ignores them

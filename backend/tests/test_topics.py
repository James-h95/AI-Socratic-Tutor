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

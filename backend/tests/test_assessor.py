from tutor import topics
from tutor.assessor import assessor_prompt
from tutor.models import Message


def test_assessor_prompt_has_focus_misconceptions_and_clean_transcript():
    subtopic = topics.get_subtopic("structures")
    history = [
        Message(role="tutor", content="What does the nucleus do?", status="complete"),
        Message(role="student", content="it controls the cell", status="complete"),
        Message(role="tutor", content="Half a repl", status="partial"),
    ]

    prompt = assessor_prompt(topics.get_topic(), subtopic, subtopic.outcomes[0], history)

    assert "Focus outcome: Describe what the nucleus, cell membrane and mitochondria do" in prompt
    assert "- The cell wall and cell membrane are the same thing" in prompt
    assert "Student: it controls the cell" in prompt
    assert "Half a repl" not in prompt  # broken replies are not evidence

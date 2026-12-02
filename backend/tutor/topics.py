"""
The only module that reads the topic file (settings.TOPIC_FILE).

Nothing else in the app hard-codes the topic: any JSON file of the same shape
(topic -> subtopics -> outcomes + misconceptions) works.
"""

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from pydantic import BaseModel, Field, TypeAdapter, model_validator


class Outcome(BaseModel):
    id: str
    text: str


class Subtopic(BaseModel):
    id: str
    title: str
    outcomes: list[Outcome] = Field(min_length=1)
    misconceptions: list[str] = []

    def outcome(self, outcome_id: str) -> Outcome | None:
        return next((o for o in self.outcomes if o.id == outcome_id), None)


class Topic(BaseModel):
    year: int
    subject: str
    topic: str
    subtopics: list[Subtopic] = Field(min_length=1)

    @model_validator(mode="after")
    def ids_are_unique(self):
        subtopic_ids = [s.id for s in self.subtopics]
        outcome_ids = [o.id for s in self.subtopics for o in s.outcomes]
        if len(set(subtopic_ids)) != len(subtopic_ids):
            raise ValueError("duplicate subtopic id in topic file")
        if len(set(outcome_ids)) != len(outcome_ids):
            raise ValueError("duplicate outcome id in topic file")
        return self


class QuickCheckChoice(BaseModel):
    label: str
    follow_up: str  # a guiding question shown after the student picks this option (never the answer)
    # Optional picture hint for the frontend (e.g. "smooth", "pattern"). Free-form so any
    # topic's file validates; the UI only draws views it knows and ignores the rest.
    view: str | None = None


class QuickCheck(BaseModel):
    """An optional tap-to-choose exercise for one outcome, authored in a companion file next to the topic."""

    question: str
    choices: list[QuickCheckChoice] = Field(min_length=2)


@lru_cache(maxsize=1)
def get_topic() -> Topic:
    """Load and validate the topic file once per process."""
    with open(settings.TOPIC_FILE, encoding="utf-8") as f:
        return Topic.model_validate(json.load(f))


def get_subtopic(subtopic_id: str) -> Subtopic | None:
    return next((s for s in get_topic().subtopics if s.id == subtopic_id), None)


@lru_cache(maxsize=4)
def _quick_checks(path: Path) -> dict[str, QuickCheck]:
    if not path.is_file():
        return {}
    return TypeAdapter(dict[str, QuickCheck]).validate_json(path.read_text(encoding="utf-8"))


def get_quick_check(outcome_id: str) -> QuickCheck | None:
    """Read optional authored exercises from the companion file for this topic."""
    path = Path(settings.TOPIC_FILE).with_suffix(".quick-checks.json")
    return _quick_checks(path).get(outcome_id)


def target_outcome(subtopic: Subtopic, secure_ids: set[str]) -> Outcome | None:
    """The outcome to work on next: the first one, in file order, that isn't secure (D2)."""
    return next((o for o in subtopic.outcomes if o.id not in secure_ids), None)

"""
The only module that reads the topic file (settings.TOPIC_FILE).

Nothing else in the app hard-codes the topic: any JSON file of the same shape
(topic -> subtopics -> outcomes + misconceptions) works.
"""

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from typing import Literal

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


class ActivityFeature(BaseModel):
    id: str
    label: str  # what the student tapped, in words (e.g. "the lines between the boxes")
    follow_up: str | None = None  # optional question to guide the student's written observation


class ChatActivity(BaseModel):
    """
    Something the tutor and student look at together during the lesson (D27), authored
    per outcome in a companion file. The student taps one feature, then writes what they
    noticed; the tutor's next reply builds on it. A tap alone never counts as progress.
    """

    id: str
    label: str  # the button, e.g. "Look at the onion"
    review_label: str = ""
    view: str | None = None  # a picture the frontend knows how to draw; unknown ones are skipped
    description: str  # what the picture shows, for the tutor's prompt only
    look_for: str  # the one thing the student is asked to look for
    invitation: str = "look at the picture"  # wording for the tutor's invitation
    tutor_note: str = ""  # extra guidance for the tutor's reply after the student uses it (prompt only)
    recommend_when_misconception: str | None = None  # the tutor suggests it when the student shows this
    features: list[ActivityFeature] = Field(min_length=1)

    def feature(self, feature_id: str) -> ActivityFeature | None:
        return next((f for f in self.features if f.id == feature_id), None)


class ActivitySlot(BaseModel):
    id: str  # also where the frontend draws the label on a known diagram
    name: str  # plain words for the slot, so the activity works without a picture
    view: str | None = None  # optional small picture hint (e.g. "yeast"); the UI ignores ones it doesn't know


class RookieActivity(BaseModel):
    """
    Teach the Rookie's "Use it" step for one subtopic (D26), authored in a companion file.

    Pat has put labels on the slots wrongly (`start`); the student puts them right
    (`answer`), then explains why. The answer never leaves the server. Two ways to fix:
      swap    tap two labels to swap them (labels on a diagram, matching cells to jobs)
      choose  pick one of `options` for each slot (sorting things into groups)
    """

    mode: Literal["swap", "choose"] = "swap"
    options: list[str] = []  # "choose" only: the groups to pick from
    diagram: str | None = None  # optional picture hint for the frontend (e.g. "plant-cell")
    pat_says: str  # what Pat did with the idea (shown to Pat's prompt, not the student)
    question: str  # what Pat asks the student to fix and explain
    slots: list[ActivitySlot] = Field(min_length=2)
    start: dict[str, str]  # slot id -> label, with Pat's mix-up
    answer: dict[str, str]  # slot id -> label, correct

    @model_validator(mode="after")
    def labels_match_slots(self):
        slot_ids = {s.id for s in self.slots}
        if set(self.start) != slot_ids or set(self.answer) != slot_ids:
            raise ValueError("start and answer must give a label for every slot")
        if self.mode == "swap" and sorted(self.start.values()) != sorted(self.answer.values()):
            raise ValueError("start and answer must use the same labels")
        if self.mode == "choose" and not set(self.start.values()) | set(self.answer.values()) <= set(self.options):
            raise ValueError("every label must be one of the options")
        if self.start == self.answer:
            raise ValueError("Pat's labels must start mixed up")
        return self

    def is_valid_answer(self, labels: dict[str, str]) -> bool:
        """Something the activity could produce: Pat's labels rearranged, or one option per slot."""
        if set(labels) != set(self.start):
            return False
        if self.mode == "choose":
            return set(labels.values()) <= set(self.options)
        return sorted(labels.values()) == sorted(self.start.values())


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


@lru_cache(maxsize=4)
def _rookie_activities(path: Path) -> dict[str, RookieActivity]:
    if not path.is_file():
        return {}
    return TypeAdapter(dict[str, RookieActivity]).validate_json(path.read_text(encoding="utf-8"))


def get_rookie_activity(subtopic_id: str) -> RookieActivity | None:
    """Optional authored "Use it" activity for this subtopic; None keeps Pat's text follow-up."""
    path = Path(settings.TOPIC_FILE).with_suffix(".rookie-activities.json")
    return _rookie_activities(path).get(subtopic_id)


@lru_cache(maxsize=4)
def _chat_activities(path: Path) -> dict[str, list[ChatActivity]]:
    if not path.is_file():
        return {}
    activities = TypeAdapter(dict[str, ChatActivity | list[ChatActivity]]).validate_json(path.read_text(encoding="utf-8"))
    return {outcome_id: entries if isinstance(entries, list) else [entries] for outcome_id, entries in activities.items()}


def get_chat_activities(outcome_id: str) -> list[ChatActivity]:
    """Optional in-chat activities for this outcome, in the order they're offered."""
    path = Path(settings.TOPIC_FILE).with_suffix(".chat-activities.json")
    return _chat_activities(path).get(outcome_id, [])


def target_outcome(subtopic: Subtopic, secure_ids: set[str]) -> Outcome | None:
    """The outcome to work on next: the first one, in file order, that isn't secure (D2)."""
    return next((o for o in subtopic.outcomes if o.id not in secure_ids), None)

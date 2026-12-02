"""Current status of each outcome in a session, derived from its assessments."""

from dataclasses import dataclass

from .models import OutcomeAssessment
from .topics import Subtopic

Level = OutcomeAssessment.Level


@dataclass
class OutcomeStatus:
    outcome_id: str
    text: str
    level: str  # "not_yet" | "partly" | "secure"
    evidence: str  # the accepted quote that made it secure, else ""


def outcome_statuses(subtopic: Subtopic, assessments: list[OutcomeAssessment]) -> list[OutcomeStatus]:
    """
    One status per outcome, in file order.

    "Secure" is sticky (D3): once an outcome has been assessed secure, a later
    lower rating doesn't undo it. Otherwise the latest assessment wins.
    `assessments` must be in creation order.
    """
    statuses = []
    for outcome in subtopic.outcomes:
        mine = [a for a in assessments if a.outcome_id == outcome.id]
        secure = next((a for a in mine if a.level == Level.SECURE), None)
        if secure:
            statuses.append(OutcomeStatus(outcome.id, outcome.text, Level.SECURE, secure.evidence))
        elif mine:
            statuses.append(OutcomeStatus(outcome.id, outcome.text, mine[-1].level, ""))
        else:
            statuses.append(OutcomeStatus(outcome.id, outcome.text, Level.NOT_YET, ""))
    return statuses


def secure_ids(statuses: list[OutcomeStatus]) -> set[str]:
    return {s.outcome_id for s in statuses if s.level == Level.SECURE}


MISSES_BEFORE_BIGGER_HINT = 3


def misses_in_a_row(assessments: list[OutcomeAssessment], outcome_id: str) -> int:
    """Consecutive incorrect / no-attempt answers on this outcome, counting back from the latest."""
    count = 0
    for a in reversed([a for a in assessments if a.outcome_id == outcome_id]):
        if a.attempt == OutcomeAssessment.Attempt.CORRECT:
            break
        count += 1
    return count


def needs_bigger_hint(assessments: list[OutcomeAssessment], outcome_id: str) -> bool:
    return misses_in_a_row(assessments, outcome_id) >= MISSES_BEFORE_BIGGER_HINT

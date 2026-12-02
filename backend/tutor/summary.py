"""
The parent summary: a report card a parent can read in about 30 seconds.

Facts (what was secured, the student's own words, time spent...) are computed
from the database in code, so the report can't invent anything. The model only
writes four short friendly sentences around those facts (D15). If the model
call fails, the parent still gets the facts.
"""

import json
import logging
from dataclasses import asdict, dataclass

from django.utils import timezone
from pydantic import BaseModel, Field

from . import llm
from .models import Message, OutcomeAssessment, RookieAttempt, Session
from .progress import MISSES_BEFORE_BIGGER_HINT, outcome_statuses
from .rookie import session_stars
from .topics import Subtopic

logger = logging.getLogger(__name__)


@dataclass
class OutcomeFact:
    id: str
    text: str
    level: str  # "not_yet" | "partly" | "secure"
    evidence: str  # the student's own words, when secure


@dataclass
class SessionFacts:
    student_name: str
    subtopic_title: str
    status: str  # "completed" or "stopped"
    date: str  # ISO date the session started
    minutes: int
    student_replies: int
    outcomes: list[OutcomeFact]
    misconceptions: list[str]  # came up at some point (may have been corrected later)
    needed_bigger_hint: bool
    stars: int  # 0-3: understand it, teach it, use it (D19)
    rookie_misconception: str  # the mix-up they corrected when teaching the Rookie, else ""
    rookie_quote: str  # their reason, in their own words


def session_facts(
    session: Session,
    subtopic: Subtopic,
    history: list[Message],
    assessments: list[OutcomeAssessment],
    rookie_attempts: list[RookieAttempt] = (),
) -> SessionFacts:
    complete = [m for m in history if m.status == Message.Status.COMPLETE]
    minutes = 0
    if complete:
        minutes = max(1, round((complete[-1].created_at - complete[0].created_at).total_seconds() / 60))

    stars = session_stars(session, list(rookie_attempts))
    taught = next((a for a in reversed(rookie_attempts) if a.teach_quote), None)

    misconceptions: list[str] = []
    for a in assessments:
        for m in a.misconceptions_shown:
            if m not in misconceptions:
                misconceptions.append(m)

    return SessionFacts(
        student_name=session.student.display_name,
        subtopic_title=subtopic.title,
        status=session.status,
        date=timezone.localtime(session.created_at).date().isoformat(),
        minutes=minutes,
        student_replies=sum(1 for m in complete if m.role == Message.Role.STUDENT),
        outcomes=[OutcomeFact(s.outcome_id, s.text, s.level, s.evidence) for s in outcome_statuses(subtopic, assessments)],
        misconceptions=misconceptions,
        needed_bigger_hint=_max_misses_in_a_row(assessments) >= MISSES_BEFORE_BIGGER_HINT,
        stars=stars.count,
        rookie_misconception=taught.misconception if taught else "",
        rookie_quote=stars.teach.quote,
    )


def _max_misses_in_a_row(assessments: list[OutcomeAssessment]) -> int:
    best = 0
    run: dict[str, int] = {}
    for a in assessments:
        run[a.outcome_id] = 0 if a.attempt == OutcomeAssessment.Attempt.CORRECT else run.get(a.outcome_id, 0) + 1
        best = max(best, run[a.outcome_id])
    return best


class SummaryText(BaseModel):
    """The friendly wording. Every field is one short sentence."""

    headline: str = Field(description="One short sentence summing up the session.")
    went_well: str = Field(description="One sentence on what the student understood (without repeating their quote).")
    to_practise: str = Field(description="One sentence on what to work on next. If everything was understood, suggest a way to stretch further.")
    ask_them: str = Field(description="One simple question the parent could ask the student at home about this topic.")


SUMMARY_SYSTEM = """\
You write a short summary of a school student's tutoring session for their parent.
The parent should be able to read it in about 30 seconds.

- Use only the facts given. Do not invent anything the student said or did.
- Plain, warm, honest language for a parent. No jargon: never say "outcome", "secure", "assessment" or "misconception".
- "Understood" means the student explained it in their own words; "partly" means some of it; "not yet" means not yet shown.
- If the session ended early, say so neutrally. If something came up that they mixed up, mention it kindly as something to revisit.
- Talk about the student by first name.
- If they taught the Rookie (a classmate character holding a common mix-up), you may mention it as a highlight: explaining an idea to someone else shows real understanding.
- Each field is ONE short sentence of at most 25 words.
- The student's own words are already shown next to each goal, so don't repeat or paraphrase their quote; say what it shows about their understanding instead.
"""


def summary_prompt(facts: SessionFacts) -> str:
    return "Facts about the session (JSON):\n" + json.dumps(asdict(facts), indent=2)


async def ensure_summary_text(session: Session, facts: SessionFacts) -> dict | None:
    """
    Return the saved wording, or write and save it the first time.
    Returns None if the model call fails; nothing is saved, so the next view tries again.
    """
    if session.parent_summary:
        return session.parent_summary["text"]
    try:
        text = await llm.write_summary(SUMMARY_SYSTEM, summary_prompt(facts), SummaryText)
    except llm.LLMError as err:
        logger.warning("Parent summary wording failed; showing facts only: %s", err)
        return None
    saved = {"text": text.model_dump(), "generated_at": timezone.now().isoformat()}
    await Session.objects.filter(id=session.id).aupdate(parent_summary=saved)
    return saved["text"]

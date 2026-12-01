"""
Server-side check on the assessor's "secure" verdicts (D4).

The model is asked to quote the student. Before we accept "secure", we check
the quote with plain code, no LLM:
  1. it really is (close to) something the student wrote,
  2. it says something (not just "yes" / "ok" / "i think so"),
  3. it isn't mostly a copy of what the tutor just said.
"""

import re
from difflib import SequenceMatcher

MATCH_THRESHOLD = 0.85  # quote vs student's words: tolerate small slips (typos, a dropped word)
ECHO_THRESHOLD = 0.9  # quote vs tutor's words: only reject near-copies
MIN_CONTENT_WORDS = 3

# Words that carry no understanding on their own.
FILLER_WORDS = {
    "a", "an", "the", "and", "or", "of", "to", "is", "are", "it", "its", "it's", "i", "im", "i'm",
    "you", "yes", "yeah", "yep", "yup", "ya", "ok", "okay", "k", "sure", "true", "right", "correct",
    "no", "nope", "so", "think", "maybe", "idk", "dunno", "don't", "dont", "know", "um", "uh", "hmm",
    "like", "that", "this", "guess", "well", "oh",
}


def normalise(text: str) -> str:
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


def best_match_ratio(quote: str, text: str) -> float:
    """How closely `quote` appears somewhere inside `text` (1.0 = exactly)."""
    q, t = normalise(quote), normalise(text)
    if not q or not t:
        return 0.0
    if q in t:
        return 1.0
    q_len = len(q.split())
    words = t.split()
    best = 0.0
    # Compare against windows of text about as long as the quote.
    for size in {max(1, q_len - 1), q_len, q_len + 1}:
        for start in range(max(1, len(words) - size + 1)):
            window = " ".join(words[start:start + size])
            best = max(best, SequenceMatcher(None, q, window).ratio())
    return best


def content_word_count(quote: str) -> int:
    return sum(1 for w in normalise(quote).split() if w not in FILLER_WORDS)


def check_evidence(quote: str, student_texts: list[str], recent_tutor_texts: list[str]) -> tuple[bool, str]:
    """Return (accepted, reason). `reason` explains a rejection, for logs and tests."""
    if not normalise(quote):
        return False, "no evidence quoted"
    if content_word_count(quote) < MIN_CONTENT_WORDS:
        return False, "agreement or too short to show understanding"
    if max((best_match_ratio(quote, s) for s in student_texts), default=0.0) < MATCH_THRESHOLD:
        return False, "quote not found in the student's messages"
    if any(best_match_ratio(quote, t) >= ECHO_THRESHOLD for t in recent_tutor_texts):
        return False, "student repeated the tutor's words"
    return True, ""

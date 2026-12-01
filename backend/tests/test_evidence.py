import pytest

from tutor.evidence import best_match_ratio, check_evidence, normalise

STUDENT = [
    "um i think its because every living thing is made of cells, even tiny ones",
    "Like bacteria are just one cell!",
]
TUTOR = ["Great thinking. Can you name a living thing that is made of only one cell?"]


def test_normalise_ignores_case_punctuation_and_curly_quotes():
    assert normalise("  It’s  MADE of Cells!! ") == "it's made of cells"


def test_exact_quote_is_accepted():
    assert check_evidence("every living thing is made of cells", STUDENT, TUTOR) == (True, "")


def test_small_slips_in_the_quote_are_tolerated():
    # The assessor "tidied" the student's words slightly.
    assert best_match_ratio("every living thing is made up of cells", STUDENT[0]) >= 0.85
    assert check_evidence("Every living thing is made up of cells.", STUDENT, TUTOR)[0]


@pytest.mark.parametrize("quote", ["yes", "ok i think so", "yeah right", "", "   "])
def test_agreement_or_empty_is_rejected(quote):
    accepted, _ = check_evidence(quote, ["yes", "ok i think so", "yeah right"], TUTOR)
    assert not accepted


def test_quote_the_student_never_wrote_is_rejected():
    accepted, reason = check_evidence("cells are the smallest unit that can carry out life processes", STUDENT, TUTOR)
    assert not accepted
    assert reason == "quote not found in the student's messages"


def test_echo_of_the_tutor_is_rejected():
    student = ["a living thing that is made of only one cell"]
    accepted, reason = check_evidence("a living thing that is made of only one cell", student, TUTOR)
    assert not accepted
    assert reason == "student repeated the tutor's words"

"""The GPA formula of the Grading Policy and the approved rules for repeats and gaps."""

from decimal import Decimal

from app.core.gpa import Attempt, cgpa, gpa, passed


def attempt(course, points, hours=3, status="completed", result="pass"):
    if result == "fail":
        points = 0
    return Attempt(course, hours, status, result, None if points is None else Decimal(str(points)))


def test_gpa_is_weighted_by_credit_hours():
    assert gpa([attempt(1, 4, hours=3), attempt(2, 2, hours=1)]) == Decimal("3.50")


def test_it_is_rounded_to_two_decimals():
    assert gpa([attempt(1, 4), attempt(2, 3.3), attempt(3, 3.3)]) == Decimal("3.53")


def test_a_failed_course_counts_as_zero():
    assert gpa([attempt(1, 4), attempt(2, 0, result="fail")]) == Decimal("2.00")


def test_the_latest_attempt_of_a_repeated_course_counts():
    attempts = [attempt(1, 0, result="fail"), attempt(1, 3)]
    assert cgpa(attempts) == Decimal("3.00") and passed(attempts, 1)


def test_incomplete_and_withdrawn_courses_are_left_out():
    attempts = [attempt(1, 3), attempt(2, None, status="incomplete", result="incomplete"),
                attempt(3, None, status="withdrawn", result=None),
                attempt(1, None, status="registered", result=None)]
    assert cgpa(attempts) == Decimal("3.00")
    assert not passed(attempts, 2)


def test_no_graded_course_means_no_gpa():
    assert gpa([]) is None and cgpa([attempt(1, None, status="registered", result=None)]) is None

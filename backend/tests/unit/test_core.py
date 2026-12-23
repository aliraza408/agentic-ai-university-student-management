"""Grading scale and password hashing."""

from decimal import Decimal

import pytest

from app.core.grading import grade_for
from app.core.security import hash_password, verify_password


@pytest.mark.parametrize("marks, grade, points", [
    (100, "A", "4.00"), (85, "A", "4.00"), (84, "A-", "3.70"), (80, "A-", "3.70"), (75, "B+", "3.30"),
    (70, "B", "3.00"), (69, "B-", "2.70"), (65, "B-", "2.70"), (60, "C+", "2.30"), (55, "C", "2.00"),
    (54, "D", "1.00"), (50, "D", "1.00"), (49, "F", "0.00"),
])
def test_grade_boundaries(marks, grade, points):
    assert grade_for(marks) == (grade, Decimal(points))


@pytest.mark.parametrize("marks", [-1, 101])
def test_marks_outside_range_are_refused(marks):
    with pytest.raises(ValueError):
        grade_for(marks)


def test_password_is_hashed_and_verified():
    stored = hash_password("correct horse")
    assert "correct horse" not in stored
    assert verify_password("correct horse", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("correct horse", "not-a-hash")

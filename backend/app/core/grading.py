"""Grading scale and academic rules. Proposed values: see docs/architecture.md."""

from decimal import Decimal

# (minimum percentage, grade, grade points), highest first.
GRADE_SCALE = (
    (85, "A", Decimal("4.00")),
    (80, "A-", Decimal("3.70")),
    (75, "B+", Decimal("3.30")),
    (71, "B", Decimal("3.00")),
    (68, "B-", Decimal("2.70")),
    (64, "C+", Decimal("2.30")),
    (61, "C", Decimal("2.00")),
    (58, "C-", Decimal("1.70")),
    (54, "D+", Decimal("1.30")),
    (50, "D", Decimal("1.00")),
    (0, "F", Decimal("0.00")),
)

MINIMUM_ATTENDANCE_PERCENT = 75


def grade_for(percentage: Decimal | int) -> tuple[str, Decimal]:
    if not 0 <= percentage <= 100:
        raise ValueError("percentage must be between 0 and 100")
    return next((grade, points) for minimum, grade, points in GRADE_SCALE if percentage >= minimum)

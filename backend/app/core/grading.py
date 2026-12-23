"""Grading scale and academic rules.

The scale is the Grading Policy's (NUT-ACA-GRD-007). The policy gives no grade
for 50-54, so D (1.00) fills that range. See docs/architecture.md.
"""

from decimal import Decimal

# (minimum percentage, grade, grade points), highest first.
GRADE_SCALE = (
    (85, "A", Decimal("4.00")),
    (80, "A-", Decimal("3.70")),
    (75, "B+", Decimal("3.30")),
    (70, "B", Decimal("3.00")),
    (65, "B-", Decimal("2.70")),
    (60, "C+", Decimal("2.30")),
    (55, "C", Decimal("2.00")),
    (50, "D", Decimal("1.00")),
    (0, "F", Decimal("0.00")),
)

MINIMUM_ATTENDANCE_PERCENT = 75


def grade_for(percentage: Decimal | int) -> tuple[str, Decimal]:
    if not 0 <= percentage <= 100:
        raise ValueError("percentage must be between 0 and 100")
    return next((grade, points) for minimum, grade, points in GRADE_SCALE if percentage >= minimum)

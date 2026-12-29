"""GPA, CGPA and prerequisites, computed from graded attempts.

GPA = sum of (grade point x credit hours) / total credit hours (Grading Policy, NUT-ACA-GRD-007).
Approved rules: the latest attempt of a repeated course counts, and incomplete or withdrawn
attempts are left out. A failed course counts with zero points.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Attempt:
    course_id: int
    credit_hours: int
    status: str  # enrollment status
    result_status: str | None
    grade_points: Decimal | None

    @property
    def graded(self) -> bool:
        return (self.status == "completed" and self.grade_points is not None
                and self.result_status in ("pass", "fail"))


def gpa(attempts: Iterable[Attempt]) -> Decimal | None:
    """GPA of the graded attempts given; None when there are none."""
    graded = [a for a in attempts if a.graded]
    hours = sum(a.credit_hours for a in graded)
    if not hours:
        return None
    points = sum(a.grade_points * a.credit_hours for a in graded)
    return (points / hours).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def latest_graded(attempts: Iterable[Attempt]) -> dict[int, Attempt]:
    """The attempt that counts for each course. Attempts must be oldest first."""
    return {a.course_id: a for a in attempts if a.graded}


def cgpa(attempts: Iterable[Attempt]) -> Decimal | None:
    return gpa(latest_graded(attempts).values())


def passed(attempts: Iterable[Attempt], course_id: int) -> bool:
    latest = latest_graded(attempts).get(course_id)
    return bool(latest) and latest.result_status == "pass"

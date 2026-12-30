"""Attendance figures, as the Attendance Policy (NUT-ACA-ATT-001) defines them.

Excused classes stay in the classes held and do not count as attended.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal


@dataclass(frozen=True)
class Figures:
    attended: int
    absent: int
    excused: int
    held: int
    percentage: Decimal | None  # None until a class has been held
    meets_minimum: bool | None


def summarize(present: int, absent: int, excused: int, minimum: int) -> Figures:
    held = present + absent + excused
    if not held:
        return Figures(0, 0, 0, 0, None, None)
    # Rounded down, so a figure below the minimum is never shown as reaching it.
    percentage = (Decimal(present) * 100 / held).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return Figures(present, absent, excused, held, percentage, present * 100 >= minimum * held)


def working_days_after(start: date, days: int) -> date:
    """The last day of a period counted in working days (Monday to Friday) after `start`."""
    day = start
    while days:
        day += timedelta(days=1)
        if day.weekday() < 5:
            days -= 1
    return day

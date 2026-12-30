"""The attendance correction period counts Monday to Friday."""

from datetime import date

import pytest

from app.core.attendance import working_days_after


@pytest.mark.parametrize("marked,last_day", [
    (date(2026, 12, 7), date(2026, 12, 14)),   # Monday -> next Monday
    (date(2026, 12, 11), date(2026, 12, 18)),  # Friday -> next Friday
    (date(2026, 12, 12), date(2026, 12, 18)),  # Saturday -> the following Friday
])
def test_five_working_days(marked, last_day):
    assert working_days_after(marked, 5) == last_day

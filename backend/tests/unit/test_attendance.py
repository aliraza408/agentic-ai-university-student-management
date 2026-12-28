"""The attendance rule of the Attendance Policy."""

from decimal import Decimal

import pytest

from app.core.attendance import summarize


def test_excused_classes_stay_in_the_classes_held():
    figures = summarize(present=14, absent=4, excused=2, minimum=75)
    assert (figures.held, figures.percentage, figures.meets_minimum) == (20, Decimal("70.00"), False)


@pytest.mark.parametrize("present,absent,meets", [(15, 5, True), (18, 6, True), (17, 6, False)])
def test_exactly_the_minimum_meets_it(present, absent, meets):
    assert summarize(present, absent, 0, 75).meets_minimum is meets


def test_a_figure_is_never_rounded_up_to_the_minimum():
    assert summarize(2999, 1001, 0, 75).percentage == Decimal("74.97")
    assert summarize(29999, 10001, 0, 75).percentage == Decimal("74.99")


def test_no_classes_means_no_percentage():
    figures = summarize(0, 0, 0, 75)
    assert figures.percentage is None and figures.meets_minimum is None

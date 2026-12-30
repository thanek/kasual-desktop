import pytest

from domain.system.bounded_value import BoundedValue


class Level(BoundedValue):
    MIN = 5


@pytest.mark.parametrize("given, kept", [(42, 42), (5, 5), (100, 100), (4, 5), (-5, 5), (150, 100)])
def test_a_value_is_kept_within_the_range(given, kept):
    assert Level(given).value == kept


@pytest.mark.parametrize("start, delta, reached", [(50, 10, 60), (50, -10, 40), (95, 10, 100), (7, -10, 5)])
def test_adjusting_moves_it_within_the_range(start, delta, reached):
    assert Level(start).adjusted(delta) == Level(reached)


def test_adjusting_leaves_the_original_alone():
    level = Level(50)
    level.adjusted(10)
    assert level.value == 50


def test_levels_are_compared_by_value():
    assert Level(42) == Level(42)
    assert Level(42) != Level(43)

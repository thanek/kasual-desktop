from domain.system.brightness import Brightness


def test_never_goes_down_to_a_black_screen():
    assert Brightness(0).value == Brightness.MIN > 0


def test_starts_at_seventy_and_moves_in_steps_of_ten():
    assert (Brightness.DEFAULT, Brightness.STEP) == (70, 10)

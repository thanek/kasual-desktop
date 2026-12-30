from domain.system.volume import Volume


def test_goes_all_the_way_down_to_silence():
    assert Volume(0).value == 0


def test_starts_halfway_and_moves_in_steps_of_five():
    assert (Volume.DEFAULT, Volume.STEP) == (50, 5)

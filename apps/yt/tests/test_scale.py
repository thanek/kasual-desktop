import pytest

from yt import keep_webengine_from_cutting_the_page_off


@pytest.mark.parametrize("before, after", [
    ({"QT_SCALE_FACTOR": "0.75", "QT_FONT_DPI": "96"}, {"QT_FONT_DPI": "96"}),
    ({"QT_SCALE_FACTOR": "1.5"}, {"QT_SCALE_FACTOR": "1.5"}),
    ({}, {}),
])
def test_the_page_is_never_drawn_smaller_than_the_screen(before, after):
    keep_webengine_from_cutting_the_page_off(before)
    assert before == after

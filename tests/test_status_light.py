"""The light on a tile: how it moves in each status, and when its clock ticks."""

import pytest
from PyQt6.QtCore import QRect, QRectF
from PyQt6.QtWidgets import QWidget

from domain.appearance.interface_effect import NO_EFFECT, SMOOTH
from domain.catalog.app_status import AppStatus
from infrastructure.common.qt.desktop.heartbeat import Heartbeat
from infrastructure.common.qt.desktop.status_light import BAR_H, DOT_H, Shape, StatusLight
from infrastructure.common.qt.ui import effects, styles

_CHANGED_OVER_S = 0.5
_REST_S = 0.5
_RESTED_S = _CHANGED_OVER_S + _REST_S
_BREATH_S = 3.2
_STRETCH_AND_BACK_S = 1.6


@pytest.fixture(autouse=True)
def lively():
    effects.wear(SMOOTH)
    yield
    effects.wear(NO_EFFECT)


@pytest.fixture
def now():
    return [0.0]


@pytest.fixture
def heartbeat(qapp, now):
    return Heartbeat(seconds=lambda: now[0])


@pytest.fixture
def light(heartbeat, qtbot):
    tile = QWidget()
    qtbot.addWidget(tile)
    light = StatusLight(heartbeat, tile)
    light.fit(QRect(0, 0, 200, 300))
    light.set_tile_focused(True)
    yield light
    tile.close()


def _shape_at(light, now, seconds):
    now[0] = seconds
    return light.look()[0]


def _shapes(light, now, since=_CHANGED_OVER_S, seconds=8):
    return [_shape_at(light, now, since + step / 20) for step in range(seconds * 20)]


def _color(light):
    return light.look()[1].name()


def test_a_starting_app_has_a_dot_gliding_from_end_to_end(light, now):
    light.show_status(AppStatus.STARTING)
    shapes = _shapes(light, now)
    assert {shape.stretch for shape in shapes} == {0.0}
    assert min(shape.place for shape in shapes) < 0.02
    assert max(shape.place for shape in shapes) > 0.98


def test_the_dot_stretches_into_the_bar_once_the_app_runs(light, now):
    light.show_status(AppStatus.STARTING)
    _shape_at(light, now, 0.9)
    dot, color = light.look()
    light.show_status(AppStatus.RUNNING)
    assert light.look() == (dot, color)
    stretches = [_shape_at(light, now, 0.9 + step / 20).stretch for step in range(11)]
    assert stretches == sorted(stretches)
    assert stretches[-1] == pytest.approx(1.0)
    assert _color(light) == styles.qcolor(styles.colors().running).name()


def test_a_running_app_has_a_bar_breathing_shallowly(light, now):
    light.show_status(AppStatus.RUNNING)
    stretches = [shape.stretch for shape in _shapes(light, now)]
    assert 0.85 < min(stretches) < 0.87
    assert max(stretches) == 1.0


def test_the_bar_rests_at_its_full_width_before_every_breath(light, now):
    light.show_status(AppStatus.RUNNING)
    for since in (_CHANGED_OVER_S, _CHANGED_OVER_S + _REST_S + _BREATH_S):
        resting = {_shape_at(light, now, since + _REST_S * step / 10).stretch for step in range(1, 10)}
        assert resting == {1.0}
        assert _shape_at(light, now, since + _REST_S + _BREATH_S / 2).stretch < 0.87


def test_the_bar_fills_up_and_stays_still_once_the_focus_leaves_the_tile(light, heartbeat, now):
    heartbeat.play()
    light.show_status(AppStatus.RUNNING)
    breathing = _shape_at(light, now, 3.0)
    light.set_tile_focused(False)
    assert breathing.stretch < 0.9
    assert light.look()[0] == breathing
    assert {shape.stretch for shape in _shapes(light, now, since=3.0 + _CHANGED_OVER_S)} == {1.0}
    heartbeat.beat.emit()
    assert not heartbeat.ticking
    assert not light.isHidden()


def test_the_bar_breathes_again_once_the_focus_is_back(light, heartbeat, now):
    heartbeat.play()
    light.set_tile_focused(False)
    light.show_status(AppStatus.RUNNING)
    now[0] = _RESTED_S
    heartbeat.beat.emit()
    light.set_tile_focused(True)
    assert heartbeat.ticking
    assert min(shape.stretch for shape in _shapes(light, now, since=_RESTED_S)) < 0.87


@pytest.mark.parametrize("status", [AppStatus.STARTING, AppStatus.CLOSING])
def test_starting_and_closing_move_on_any_tile(light, now, status):
    light.set_tile_focused(False)
    light.show_status(status)
    assert len(set(_shapes(light, now))) > 10


def test_a_closing_app_shrinks_its_bar_to_a_dot_of_another_color(light, now):
    light.show_status(AppStatus.RUNNING)
    _shape_at(light, now, _RESTED_S)
    running_color = _color(light)
    light.show_status(AppStatus.CLOSING)
    shape = _shape_at(light, now, _RESTED_S + _CHANGED_OVER_S)
    assert shape.stretch == 0.0
    assert _color(light) != running_color


def test_the_closing_dot_rests_then_keeps_turning_into_a_bar_and_back(light, now):
    light.show_status(AppStatus.CLOSING)
    cycle_s = _REST_S + _STRETCH_AND_BACK_S
    for since in (_CHANGED_OVER_S, _CHANGED_OVER_S + cycle_s):
        assert _shape_at(light, now, since + 0.9 * _REST_S).stretch == 0.0
        assert _shape_at(light, now, since + _REST_S + _STRETCH_AND_BACK_S / 2).stretch == pytest.approx(1.0)
        assert _shape_at(light, now, since + cycle_s - 0.01).stretch < 0.01


def _lightness_over_a_while(light, now):
    lightness = []
    for step in range(80):
        now[0] = _CHANGED_OVER_S + step / 20
        lightness.append(light.look()[1].lightness())
    return lightness


@pytest.mark.parametrize("status", [AppStatus.STARTING, AppStatus.RUNNING, AppStatus.CLOSING])
def test_a_moving_light_pulses_lighter_and_darker_than_its_color(light, now, status):
    light.show_status(status)
    base = styles.qcolor(styles.colors().stopping if status is AppStatus.CLOSING
                         else styles.colors().running).lightness()
    lightness = _lightness_over_a_while(light, now)
    assert min(lightness) < base < max(lightness)


def test_a_running_light_keeps_its_color_once_the_focus_leaves_the_tile(light, now):
    light.set_tile_focused(False)
    light.show_status(AppStatus.RUNNING)
    assert len(set(_lightness_over_a_while(light, now))) == 1


def test_without_an_effect_the_light_does_not_pulse(light, now):
    effects.wear(NO_EFFECT)
    light.show_status(AppStatus.STARTING)
    assert len(set(_lightness_over_a_while(light, now))) == 1


@pytest.mark.parametrize("status", [AppStatus.STARTING, AppStatus.RUNNING])
def test_a_light_grows_out_of_nothing(light, now, status):
    light.show_status(status)
    sizes = [_shape_at(light, now, step / 20).size for step in range(11)]
    assert sizes[0] == 0.0
    assert sizes == sorted(sizes)
    assert sizes[-1] == 1.0


@pytest.mark.parametrize("status", [AppStatus.STARTING, AppStatus.RUNNING, AppStatus.CLOSING])
def test_a_light_shrinks_to_nothing_before_it_goes_out(light, heartbeat, now, status):
    light.show_status(status)
    _shape_at(light, now, _RESTED_S)
    before = light.look()
    light.show_status(AppStatus.IDLE)
    assert light.look() == before
    sizes = [_shape_at(light, now, _RESTED_S + step / 20).size for step in range(10)]
    assert sizes == sorted(sizes, reverse=True)
    assert sizes[-1] < 0.01
    heartbeat.beat.emit()
    assert not light.isHidden()
    now[0] = _RESTED_S + _CHANGED_OVER_S
    heartbeat.beat.emit()
    assert light.isHidden()


def test_an_app_started_again_grows_the_light_back_from_where_it_was(light, now):
    light.show_status(AppStatus.CLOSING)
    _shape_at(light, now, _RESTED_S)
    light.show_status(AppStatus.IDLE)
    fading = _shape_at(light, now, _RESTED_S + 0.1)
    light.show_status(AppStatus.STARTING)
    assert 0.0 < fading.size < 1.0
    assert light.look()[0] == fading


def test_without_an_effect_the_light_goes_out_at_once(light):
    effects.wear(NO_EFFECT)
    light.show_status(AppStatus.RUNNING)
    light.show_status(AppStatus.IDLE)
    assert light.isHidden()


def test_the_narrower_the_light_the_thicker_it_gets():
    room = QRectF(0, 0, 140, DOT_H)
    dot, breath, bar = (Shape(0.5, stretch).within(room) for stretch in (0.0, 0.86, 1.0))
    assert dot.width() == dot.height() == DOT_H
    assert bar.height() == BAR_H
    assert bar.width() == room.width()
    assert bar.height() < breath.height() < dot.height()
    assert {light.center().y() for light in (dot, breath, bar)} == {room.center().y()}


def test_without_an_effect_a_still_dot_tells_starting_from_running(light, now):
    effects.wear(NO_EFFECT)
    light.show_status(AppStatus.STARTING)
    assert {shape.stretch for shape in _shapes(light, now)} == {0.0}
    light.show_status(AppStatus.RUNNING)
    assert {shape.stretch for shape in _shapes(light, now)} == {1.0}


def test_the_clock_ticks_only_in_front_and_with_a_light_on(light, heartbeat, now):
    heartbeat.play()
    assert not heartbeat.ticking
    light.show_status(AppStatus.RUNNING)
    assert heartbeat.ticking
    heartbeat.pause()
    assert not heartbeat.ticking
    heartbeat.play()
    assert heartbeat.ticking
    light.show_status(AppStatus.IDLE)
    assert heartbeat.ticking
    now[0] = _CHANGED_OVER_S
    heartbeat.beat.emit()
    assert not heartbeat.ticking


def test_the_clock_outlives_a_deleted_light(light, heartbeat, qtbot):
    heartbeat.play()
    light.show_status(AppStatus.RUNNING)
    light.deleteLater()
    qtbot.waitUntil(lambda: not heartbeat.ticking)

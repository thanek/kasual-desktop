import threading

from infrastructure.common.qt.background_lookup import BackgroundLookup
from infrastructure.common.qt.gui_thread import GuiThread


def test_the_answer_comes_back_on_the_thread_that_asked(qtbot):
    lookup, answers = BackgroundLookup(), []
    lookup.start(threading.get_ident, then=lambda looked_up_on: answers.append(
        (looked_up_on, threading.get_ident())))
    qtbot.waitUntil(lambda: bool(answers))
    looked_up_on, answered_on = answers[0]
    assert looked_up_on != answered_on == threading.get_ident()
    assert lookup.is_running is False


def test_a_lookup_that_fails_answers_with_nothing(qtbot):
    lookup, answers = BackgroundLookup(), []
    lookup.start(lambda: 1 / 0, then=answers.append)
    qtbot.waitUntil(lambda: answers == [None])


def test_only_the_latest_lookup_answers(qtbot):
    lookup, answers, release = BackgroundLookup(), [], threading.Event()
    lookup.start(lambda: release.wait(5) and "stale", then=answers.append)
    lookup.abandon()
    lookup.start(lambda: "fresh", then=lambda answer: answers.append(answer))
    release.set()
    qtbot.waitUntil(lambda: bool(answers))
    qtbot.wait(50)
    assert answers == ["fresh"]


def test_a_background_thread_gets_its_answer_from_the_gui_thread(qtbot):
    gui, lookup, answers = GuiThread(), BackgroundLookup(), []
    lookup.start(lambda: gui.call(threading.get_ident), then=answers.append)
    qtbot.waitUntil(lambda: bool(answers))
    assert answers == [threading.get_ident()]


def test_the_gui_thread_answers_itself_at_once(qtbot):
    assert GuiThread().call(lambda: "here") == "here"

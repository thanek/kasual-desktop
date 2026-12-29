from unittest.mock import MagicMock

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.provisioning.add_apps import AppAdder
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.recommended_apps import RecommendedApps
from infrastructure.common.qt.desktop.app_add_controller import AppAddController


def _candidate(key, args=()):
    return CandidateApp(key, App(name=key.title(), command=key, args=args),
                        order=10, default_selected=True)


STEAM = _candidate("steam", ("steam://open/bigpicture",))
GIMP = _candidate("gimp")


class FakeSource:
    def __init__(self, candidates):
        self._candidates = candidates

    def scan(self):
        return list(self._candidates)

    def candidates(self):
        return list(self._candidates)


class FakeStore:
    def __init__(self):
        self.removed = []

    def append(self, candidate):
        return App(name=candidate.app.name, command=candidate.app.command,
                   args=candidate.app.args, id=candidate.key)

    def remove(self, app):
        self.removed.append(app.id)


class FakeTileBar:
    def __init__(self, apps):
        self._apps = apps

    def add_app(self, app):
        self._apps.append(app)

    def pin_launched(self, index, app):
        self._apps.pin_launched(index, app)

    def unpin_app(self, index):
        self._apps.remove(index)

    def show_picker_on_its_way(self, on_its_way):
        self.picker_on_its_way = on_its_way


class LookupWaiting:
    def __init__(self):
        self.is_running = False

    def start(self, look_up, then):
        self.is_running = True
        self._look_up, self._then = look_up, then

    def abandon(self):
        self.is_running = False

    def finish(self):
        if self.is_running:
            self.is_running = False
            self._then(self._look_up())


class LookupAnsweringAtOnce(LookupWaiting):
    def start(self, look_up, then):
        super().start(look_up, then)
        self.finish()


def _controller(mock_gamepad, pinned=(), recommended=(STEAM,), others=(GIMP,), lookup=None):
    apps = LiveCatalog(AppCatalog(tuple(pinned)))
    store = FakeStore()
    restored = []
    controller = AppAddController(
        apps, AppAdder(FakeSource(others), store, [RecommendedApps(FakeSource(recommended))]),
        mock_gamepad, MagicMock(), FakeTileBar(apps), MagicMock(), MagicMock(),
        restore_hints=lambda: restored.append(1), lookup=lookup or LookupAnsweringAtOnce(),
    )
    return controller, apps, store, restored


class TestAppAddController:
    def test_switching_an_app_on_adds_its_tile_at_once(self, mock_gamepad):
        controller, apps, _, _ = _controller(mock_gamepad)
        controller.show()
        controller._picker._handle_pad("select")
        assert [app.id for app in apps] == ["steam"]
        assert controller._picker._closed is False

    def test_switching_on_a_running_game_keeps_its_one_tile(self, mock_gamepad):
        controller, apps, _, _ = _controller(mock_gamepad)
        apps.launch(App(name="Steam", command="steam", args=("steam://open/bigpicture",), id="launched"))
        controller.show()
        controller._picker._handle_pad("select")
        assert [app.id for app in apps] == ["steam"]
        assert apps.pinned_count == 1

    def test_switching_a_pinned_app_off_removes_its_tile(self, mock_gamepad):
        files = App(name="Files", command="files", id="files")
        steam = App(name="Steam", command="steam", args=("steam://open/bigpicture",), id="st")
        controller, apps, store, _ = _controller(mock_gamepad, pinned=(files, steam))
        controller.show()
        assert controller._picker._rows[0].toggle.isChecked() is True
        controller._picker._handle_pad("select")
        assert [app.id for app in apps] == ["files"]
        assert store.removed == ["st"]

    def test_closing_restores_the_tile_hints(self, mock_gamepad):
        controller, _, _, restored = _controller(mock_gamepad)
        controller.show()
        controller._picker._handle_pad("cancel")
        assert restored == [1]
        assert controller._picker is None

    def test_nothing_to_offer_opens_nothing(self, mock_gamepad):
        controller, _, _, _ = _controller(mock_gamepad, recommended=(), others=())
        controller.show()
        assert controller._picker is None


class TestPickerOnItsWay:
    def test_the_tile_shows_it_until_the_picker_opens(self, mock_gamepad):
        lookup = LookupWaiting()
        controller, _, _, _ = _controller(mock_gamepad, lookup=lookup)
        controller.show()
        assert controller._tilebar.picker_on_its_way is True
        assert controller._picker is None
        lookup.finish()
        assert controller._tilebar.picker_on_its_way is False
        assert controller._picker is not None

    def test_nothing_to_offer_calms_the_tile(self, mock_gamepad):
        controller, _, _, _ = _controller(mock_gamepad, recommended=(), others=())
        controller.show()
        assert controller._tilebar.picker_on_its_way is False

    def test_a_failed_lookup_calms_the_tile(self, mock_gamepad):
        controller, _, _, _ = _controller(mock_gamepad)
        controller._open(None)
        assert controller._tilebar.picker_on_its_way is False
        assert controller._picker is None

    def test_an_abandoned_picker_never_opens(self, mock_gamepad):
        lookup = LookupWaiting()
        controller, _, _, _ = _controller(mock_gamepad, lookup=lookup)
        controller.show()
        controller.abandon()
        lookup.finish()
        assert controller._picker is None

    def test_dismissing_overlays_calls_the_picker_off(self, mock_gamepad):
        lookup = LookupWaiting()
        controller, _, _, _ = _controller(mock_gamepad, lookup=lookup)
        controller.show()
        controller.cancel()
        lookup.finish()
        assert controller._picker is None
        assert controller._tilebar.picker_on_its_way is False

from domain.catalog.app import App
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import STREAMING_SERVICES, starter_candidates
from domain.provisioning.game_origin import launcher_of, library_of
from domain.provisioning.recommended_apps import RECOMMENDED, RecommendedApps, library_name, library_title
from tests.test_provisioning import FakeDiscovery, FakeStarters


def _starters():
    return starter_candidates(FakeDiscovery({"steam", "heroic", "firefox"}), "/opt/kd")


def test_the_library_holds_every_streaming_service_and_the_file_browser():
    keys = {game.key for game in RecommendedApps(FakeStarters(_starters())).shelf().games}
    assert {"files", *(service.key for service in STREAMING_SERVICES)} <= keys


def test_every_recommended_app_belongs_to_the_library():
    assert {library_of(starter.app) for starter in _starters()} == {RECOMMENDED}


def test_a_recommended_app_wears_no_launcher_badge():
    assert not any(launcher_of(starter.app) for starter in _starters())


def test_a_page_the_user_added_is_not_recommended():
    page = App(name="Page", command="/opt/kd/apps/web/web.sh", args=("https://example.com",))
    assert library_of(page) is None


def test_a_game_belongs_to_its_launcher():
    assert library_of(App(name="Game", command="steam", args=("steam://rungameid/1",))) == "Steam"


def test_the_file_browser_on_windows_keeps_its_window_identity():
    files = CandidateApp("files", App(name="File Browser", command="pythonw.exe", args=("C:\\kd\\file_browser.py",)),
                         order=0, default_selected=True)
    shelf = RecommendedApps(FakeStarters([files])).shelf()
    assert shelf.games[0].app.wm_class == "kasual-file-browser"


def test_only_the_recommended_go_by_their_own_name():
    assert (library_name(RECOMMENDED), library_title(RECOMMENDED)) == ("Recommended apps", "Recommended apps")
    assert (library_name("Steam"), library_title("Steam")) == ("Steam", "Steam library")

"""Tests for the pure provisioning domain: catalog, selection, use-case."""

from domain.catalog.app import App
from domain.provisioning.add_apps import AppAdder, AppOffer
from domain.provisioning.game_library import GameShelf
from domain.provisioning.recommended_apps import RECOMMENDED, RecommendedApps
from domain.provisioning.heroic_games import HeroicInstall, heroic_shelf
from domain.provisioning.steam_games import SteamInstall, steam_shelf
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import (
    is_pinned, order_for_adding, pinned_index, starter_candidates, with_bundled_identity,
)
from domain.provisioning.selection import AppSelection
from domain.provisioning.provisioning import Provisioning, needs_provisioning


class FakeDiscovery:
    """An AppDiscovery whose available commands and themed icons are fixed up front."""

    def __init__(self, available: set[str], icons: set[str] | None = None, snap_firefox: bool = False):
        self._available = available
        self._icons = icons or set()
        self._snap_firefox = snap_firefox

    def is_available(self, command: str) -> bool:
        return command in self._available

    def runs_the_web_kiosk(self) -> bool:
        return "firefox" in self._available and not self._snap_firefox

    def system_icon(self, names: tuple[str, ...]) -> str | None:
        return next((n for n in names if n in self._icons), None)

    def extra_candidates(self):
        return []


class FakeProvisioning:
    """An AppProvisioning recording what it was asked to provision."""

    def __init__(self, provisioned: bool = False):
        self._provisioned = provisioned
        self.received = None

    def is_provisioned(self) -> bool:
        return self._provisioned

    def provision(self, candidates) -> None:
        self.received = list(candidates)
        self._provisioned = True


# ── starter_candidates ──────────────────────────────────────────────────────

class TestStarterCandidates:
    def test_bundled_always_present_with_resolved_paths(self):
        cands = starter_candidates(FakeDiscovery(set()), bundled_base="/opt/kd")
        by_key = {c.key: c for c in cands}
        assert "files" in by_key
        assert by_key["files"].app.command == "/opt/kd/apps/file_browser/file_browser.sh"

    def test_system_apps_filtered_by_availability(self):
        none = {c.key for c in starter_candidates(FakeDiscovery(set()), "/x")}
        assert "steam" not in none and "heroic" not in none

        both = {c.key for c in starter_candidates(
            FakeDiscovery({"steam", "heroic"}), "/x")}
        assert "steam" in both and "heroic" in both

    def test_only_available_system_app_included(self):
        keys = {c.key for c in starter_candidates(FakeDiscovery({"steam"}), "/x")}
        assert "steam" in keys and "heroic" not in keys

    def test_defaults_selected_when_present(self):
        cands = starter_candidates(FakeDiscovery({"steam", "heroic"}), "/x")
        assert all(c.default_selected for c in cands)

    def test_steam_is_a_game_with_hold_trigger(self):
        steam = next(c for c in starter_candidates(FakeDiscovery({"steam"}), "/x")
                     if c.key == "steam")
        assert steam.app.is_game
        assert steam.app.recall_menu_trigger == "GLOBAL_LEAVING_HOME"
        assert steam.order == 10

    def test_falls_back_to_glyph_when_system_has_no_real_icon(self):
        steam = next(c for c in starter_candidates(FakeDiscovery({"steam"}), "/x")
                     if c.key == "steam")
        assert steam.app.icon == "fa5b.steam"
        assert steam.app.icon_theme is None

    def test_prefers_real_system_icon_keeping_glyph_fallback(self):
        cands = starter_candidates(
            FakeDiscovery({"steam", "firefox"}, icons={"steam", "youtube"}), "/x")
        steam = next(c for c in cands if c.key == "steam")
        youtube = next(c for c in cands if c.key == "youtube")
        assert steam.app.icon_theme == "steam" and steam.app.icon == "fa5b.steam"
        assert youtube.app.icon_theme == "youtube" and youtube.app.icon == "fa5b.youtube"

    def test_netflix_offered_only_with_firefox(self):
        assert "netflix" not in {c.key for c in starter_candidates(FakeDiscovery(set()), "/x")}
        assert "netflix" in {c.key for c in starter_candidates(FakeDiscovery({"firefox"}), "/x")}

    def test_netflix_opens_the_service_in_the_bundled_kiosk_launcher(self):
        netflix = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                       if c.key == "netflix")
        assert netflix.app.name == "Netflix"
        assert netflix.app.command == "/opt/kd/apps/web/web.sh"
        assert netflix.app.args == ("https://www.netflix.com",)
        assert netflix.app.wm_class == "kasual-web-netflix-com"

    def test_youtube_opens_its_tv_version_in_the_kiosk_only_with_firefox(self):
        assert "youtube" not in {c.key for c in starter_candidates(FakeDiscovery(set()), "/opt/kd")}
        youtube = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd") if c.key == "youtube")
        assert youtube.app.command == "/opt/kd/apps/web/web.sh"
        assert youtube.app.args == ("https://www.youtube.com/tv",)
        assert youtube.app.wm_class == "kasual-web-youtube-com"

    def test_prime_video_is_an_app_of_its_own_in_the_same_launcher(self):
        prime_video = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                           if c.key == "prime_video")
        assert prime_video.app.name == "Prime Video"
        assert prime_video.app.command == "/opt/kd/apps/web/web.sh"
        assert prime_video.app.args == ("https://www.primevideo.com",)
        assert prime_video.app.wm_class == "kasual-web-primevideo-com"

    def test_apple_tv_is_an_app_of_its_own_in_the_same_launcher(self):
        apple_tv = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                        if c.key == "apple_tv")
        assert apple_tv.app.name == "Apple TV"
        assert apple_tv.app.command == "/opt/kd/apps/web/web.sh"
        assert apple_tv.app.args == ("https://tv.apple.com",)
        assert apple_tv.app.wm_class == "kasual-web-tv-apple-com"

    def test_hbo_max_is_an_app_of_its_own_in_the_same_launcher(self):
        hbo_max = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                       if c.key == "hbo_max")
        assert hbo_max.app.name == "HBO Max"
        assert hbo_max.app.command == "/opt/kd/apps/web/web.sh"
        assert hbo_max.app.args == ("https://www.hbomax.com",)
        assert hbo_max.app.wm_class == "kasual-web-hbomax-com"

    def test_canal_plus_is_an_app_of_its_own_in_the_same_launcher(self):
        canal_plus = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                          if c.key == "canal_plus")
        assert canal_plus.app.name == "Canal+"
        assert canal_plus.app.command == "/opt/kd/apps/web/web.sh"
        assert canal_plus.app.args == ("https://www.canalplus.com",)
        assert canal_plus.app.wm_class == "kasual-web-canalplus-com"

    def test_disney_plus_is_an_app_of_its_own_in_the_same_launcher(self):
        disney_plus = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                           if c.key == "disney_plus")
        assert disney_plus.app.name == "Disney+"
        assert disney_plus.app.command == "/opt/kd/apps/web/web.sh"
        assert disney_plus.app.args == ("https://www.disneyplus.com",)
        assert disney_plus.app.wm_class == "kasual-web-disneyplus-com"

    def test_streaming_services_and_the_web_browser_are_recommended_like_the_rest(self):
        offered = {c.key: c for c in starter_candidates(FakeDiscovery({"firefox"}), "/x")}
        assert all(offered[key].default_selected for key in ("netflix", "prime_video", "apple_tv", "hbo_max", "canal_plus", "disney_plus", "web_browser"))

    def test_the_web_browser_is_offered_as_an_app_of_its_own(self):
        browser = next(c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
                       if c.key == "web_browser")
        assert browser.app.name == "Firefox"
        assert browser.app.command == "/opt/kd/apps/web/web.sh"
        assert browser.app.args == ()
        assert browser.app.wm_class == "kasual-web"

    def test_no_web_kiosk_apps_with_a_snap_firefox(self):
        offered = {c.key for c in starter_candidates(FakeDiscovery({"firefox"}, snap_firefox=True), "/x")}
        assert not offered & {"netflix", "prime_video", "apple_tv", "hbo_max", "canal_plus", "disney_plus", "web_browser"}

    def test_heroic_uses_reverse_dns_icon_when_present(self):
        heroic = next(
            c for c in starter_candidates(
                FakeDiscovery({"heroic"}, icons={"com.heroicgameslauncher.hgl"}), "/x")
            if c.key == "heroic")
        assert heroic.app.icon_theme == "com.heroicgameslauncher.hgl"
        assert heroic.app.icon == "fa5s.gamepad"


# ── AppSelection ──────────────────────────────────────────────────────────────

class TestAppSelection:
    def _candidates(self):
        return starter_candidates(FakeDiscovery({"steam", "heroic"}), "/x")

    def test_seeds_from_default_selected(self):
        sel = AppSelection(self._candidates())
        assert sel.count == 3
        assert all(sel.is_selected(i) for i in range(sel.count))

    def test_toggle_flips_state(self):
        sel = AppSelection(self._candidates())
        sel.toggle(0)
        assert sel.is_selected(0) is False
        sel.toggle(0)
        assert sel.is_selected(0) is True

    def test_chosen_preserves_order_and_excludes_toggled_off(self):
        cands = self._candidates()
        sel = AppSelection(cands)
        sel.toggle(1)   # drop the second candidate
        chosen = sel.chosen()
        assert chosen == [cands[0], cands[2]]

    def test_chosen_empty_when_all_off(self):
        cands = self._candidates()
        sel = AppSelection(cands)
        for i in range(sel.count):
            sel.toggle(i)
        assert sel.chosen() == []


# ── use-case ──────────────────────────────────────────────────────────────────

class TestProvisioningUseCase:
    def test_needs_provisioning_when_not_provisioned(self):
        assert needs_provisioning(FakeProvisioning(provisioned=False)) is True

    def test_does_not_need_provisioning_once_marked(self):
        assert needs_provisioning(FakeProvisioning(provisioned=True)) is False

    def test_candidates_delegates_to_starter_list(self):
        uc = Provisioning(FakeProvisioning(), FakeDiscovery({"steam"}), "/opt/kd")
        keys = {c.key for c in uc.candidates()}
        assert keys == {"files", "steam"}

    def test_complete_passes_exactly_the_chosen_candidates(self):
        fake = FakeProvisioning()
        uc = Provisioning(fake, FakeDiscovery(set()), "/x")
        chosen = uc.candidates()[:1]
        uc.complete(chosen)
        assert fake.received == chosen
        assert fake.is_provisioned() is True


# ── pinned_index (which offered app is already a tile) ──────────────────────────

class TestPinnedIndex:
    def _candidates(self):
        return {c.key: c for c in starter_candidates(FakeDiscovery({"steam", "heroic"}), "/opt/kd")}

    def test_finds_the_tile_by_launch_command(self):
        existing = [App(name="Files", command="/opt/kd/apps/file_browser/file_browser.sh"),
                    App(name="Steam", command="steam", args=("steam://open/bigpicture",))]
        assert pinned_index(self._candidates()["steam"], existing) == 1

    def test_nothing_pinned_on_an_empty_catalog(self):
        assert pinned_index(self._candidates()["steam"], []) is None

    def test_same_command_different_args_is_not_a_match(self):
        existing = [App(name="Steam", command="steam")]
        assert not is_pinned(self._candidates()["steam"], existing)

    def test_bundled_apps_match_by_absolute_command_path(self):
        existing = [App(name="File Browser", command="/opt/kd/apps/file_browser/file_browser.sh")]
        assert is_pinned(self._candidates()["files"], existing)

    def test_bundled_apps_match_wherever_kasual_desktop_runs_from(self):
        existing = [App(name="File Browser",
                        command="/usr/share/kasual-desktop/apps/file_browser/file_browser.sh"),
                    App(name="YouTube", command="/usr/share/kasual-desktop/apps/yt/yt.sh")]
        candidates = {c.key: c for c in starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")}
        existing = [with_bundled_identity(app) for app in existing]
        assert is_pinned(candidates["files"], existing)
        assert is_pinned(candidates["youtube"], existing)

    def test_netflix_matches_only_with_its_own_address(self):
        netflix = starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd")
        netflix = next(c for c in netflix if c.key == "netflix")
        elsewhere = "/usr/share/kasual-desktop/apps/web/web.sh"
        assert is_pinned(netflix, [App(name="Netflix", command=elsewhere,
                                       args=("https://www.netflix.com",))])
        assert not is_pinned(netflix, [App(name="Disney+", command=elsewhere,
                                           args=("https://www.disneyplus.com",))])


# ── order_for_adding (well-known launchers first) ───────────────────────────────

class TestOrderForAdding:
    def _cand(self, key, name, command=None):
        return CandidateApp(key, App(name=name, command=command or key),
                            order=0, default_selected=False)

    def test_well_known_lead_in_listed_order(self):
        out = order_for_adding([
            self._cand("gimp", "GIMP"),
            self._cand("heroic", "Heroic"),
            self._cand("steam", "Steam"),
        ])
        # Steam precedes Heroic (its _WELL_KNOWN order), both before plain apps.
        assert [c.key for c in out] == ["steam", "heroic", "gimp"]

    def test_rest_sorted_alphabetically_after(self):
        out = order_for_adding([
            self._cand("zed", "Zed"),
            self._cand("ark", "Ark"),
            self._cand("steam", "Steam"),
        ])
        assert [c.key for c in out] == ["steam", "ark", "zed"]

    def test_matches_well_known_by_flatpak_id(self):
        out = order_for_adding([
            self._cand("aaa", "Aaa"),
            self._cand("com.valvesoftware.Steam", "Steam", command="/usr/bin/flatpak"),
        ])
        assert out[0].key == "com.valvesoftware.Steam"

    def test_no_well_known_is_plain_alphabetical(self):
        out = order_for_adding([self._cand("b", "Beta"), self._cand("a", "Alpha")])
        assert [c.app.name for c in out] == ["Alpha", "Beta"]


# ── AppAdder (the [＋] tile) ───────────────────────────────────────────────────

class FakeInstalledApps:
    def __init__(self, candidates):
        self._candidates = list(candidates)

    def scan(self):
        return list(self._candidates)


class FakeStarters:
    def __init__(self, candidates):
        self._candidates = list(candidates)

    def candidates(self):
        return list(self._candidates)


class FakePinnedApps:
    def __init__(self):
        self.appended = []
        self.removed = []

    def append(self, candidate):
        self.appended.append(candidate)
        return App(name=candidate.app.name, command=candidate.app.command,
                   args=candidate.app.args, id=f"{candidate.key}-file")

    def remove(self, app):
        self.removed.append(app)


class FakeLibrary:
    def __init__(self, launcher, games):
        self._shelf = GameShelf(launcher, list(games))

    def shelf(self):
        return self._shelf


def _game(app_id, name):
    return steam_shelf([SteamInstall(app_id, name, state_flags=4)]).games[0]


def _installed(key, name, command, args=(), wm_class=None):
    return CandidateApp(key, App(name=name, command=command, args=args, wm_class=wm_class),
                        order=10_000, default_selected=False)


class TestAppAdder:
    def _starters(self):
        return starter_candidates(FakeDiscovery({"steam", "heroic"}), "/opt/kd")

    def _adder(self, installed=(), store=None, libraries=()):
        return AppAdder(FakeInstalledApps(installed), store or FakePinnedApps(),
                        [self._recommended(self._starters()), *libraries])

    @staticmethod
    def _recommended(starters):
        return RecommendedApps(FakeStarters(starters))

    @staticmethod
    def _recommended_offer(adder):
        return adder.offer().libraries[0].games

    def test_recommends_the_onboarding_apps_in_their_order(self):
        provisioning = Provisioning(FakePinnedApps(), FakeDiscovery({"steam", "heroic"}), "/opt/kd")
        adder = AppAdder(None, FakePinnedApps(), [RecommendedApps(provisioning)])
        assert [c.key for c in self._recommended_offer(adder)] == ["steam", "heroic", "files"]
        assert self._recommended_offer(adder) == provisioning.candidates()

    def test_the_home_screen_shows_the_apps_the_picker_recommends(self):
        adder = self._adder()
        assert adder.shelves() == adder.offer().libraries
        assert [shelf.launcher for shelf in adder.shelves()] == [RECOMMENDED]

    def test_others_are_the_installed_apps_well_known_first(self):
        offer = self._adder([_installed("zed", "Zed", "zed"),
                             _installed("ark", "Ark", "ark"),
                             _installed("lutris", "Lutris", "lutris")]).offer()
        assert [c.key for c in offer.others] == ["lutris", "ark", "zed"]

    def test_an_installed_app_already_recommended_is_not_offered_twice(self):
        offer = self._adder([_installed("steam", "Steam", "/usr/bin/steam"),
                             _installed("com.heroicgameslauncher.hgl", "Heroic",
                                        "/usr/bin/flatpak", wm_class="heroic")]).offer()
        assert offer.others == []

    def test_the_web_browser_stands_in_for_the_plain_firefox(self):
        adder = AppAdder(FakeInstalledApps([_installed("firefox", "Firefox", "/usr/bin/firefox"),
                                            _installed("zed", "Zed", "zed")]),
                         FakePinnedApps(),
                         [self._recommended(starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd"))])
        assert [c.key for c in adder.offer().others] == ["zed"]

    def test_the_web_browser_stands_in_for_a_windows_shortcut_to_firefox(self):
        shortcut = _installed("firefox", "Firefox", "C:\\Programs\\Firefox.lnk", wm_class="firefox")
        adder = AppAdder(FakeInstalledApps([shortcut]),
                         FakePinnedApps(),
                         [self._recommended(starter_candidates(FakeDiscovery({"firefox"}), "/opt/kd"))])
        assert adder.offer().others == []

    def test_the_plain_firefox_stays_on_offer_without_the_web_browser(self):
        firefox = _installed("firefox", "Firefox", "/usr/bin/firefox")
        assert self._adder([firefox]).offer().others == [firefox]

    def test_a_steam_game_is_not_mistaken_for_steam(self):
        game = _installed("game", "Game", "steam", args=("steam://rungameid/42",))
        assert self._adder([game]).offer().others == [game]

    def test_already_pinned_apps_stay_on_offer(self):
        adder = self._adder()
        existing = [App(name="Steam", command="steam", args=("steam://open/bigpicture",))]
        steam = next(c for c in self._recommended_offer(adder) if c.key == "steam")
        assert adder.is_pinned(steam, existing)

    def test_pin_stores_the_app_and_returns_its_tile(self):
        store = FakePinnedApps()
        adder = self._adder(store=store)
        steam = next(c for c in self._recommended_offer(adder) if c.key == "steam")
        app = adder.pin(steam)
        assert store.appended == [steam]
        assert app.id == "steam-file"

    def test_unpin_removes_the_pinned_tile_and_reports_where_it_was(self):
        store = FakePinnedApps()
        adder = self._adder(store=store)
        steam = next(c for c in self._recommended_offer(adder) if c.key == "steam")
        existing = [App(name="Files", command="files", id="files"),
                    App(name="Steam", command="steam", args=("steam://open/bigpicture",), id="s")]
        assert adder.unpin(steam, existing) == 1
        assert store.removed == [existing[1]]

    def test_unpin_of_an_unpinned_app_does_nothing(self):
        store = FakePinnedApps()
        adder = self._adder(store=store)
        assert adder.unpin(self._recommended_offer(adder)[0], []) is None
        assert store.removed == []

    def test_offer_is_empty_without_any_app(self):
        assert AppOffer([], []).is_empty()

    def test_a_library_with_games_is_offered_as_its_own_shelf(self):
        offer = self._adder(libraries=[FakeLibrary("Steam", [_game("1", "Cyberpunk")])]).offer()
        assert [(s.launcher, [g.key for g in s.games]) for s in offer.libraries[1:]] == [("Steam", ["steam_1"])]
        assert not offer.is_empty()

    def test_an_empty_library_is_left_out(self):
        offer = self._adder(libraries=[FakeLibrary("Steam", [])]).offer()
        assert [shelf.launcher for shelf in offer.libraries] == [RECOMMENDED]

    def test_a_game_shortcut_among_installed_apps_is_offered_only_in_its_library(self):
        shortcut = _installed("Cyberpunk", "Cyberpunk", "steam", args=("steam://rungameid/1",))
        offer = self._adder([shortcut], libraries=[FakeLibrary("Steam", [_game("1", "Cyberpunk")])]).offer()
        assert offer.others == []

    def test_the_heroic_launcher_stays_offered_beside_its_games(self):
        heroic = _installed("com.heroicgameslauncher.hgl", "Heroic Games Launcher", "heroic")
        hades = heroic_shelf([HeroicInstall("Min", "legendary", "Hades")])
        adder = AppAdder(FakeInstalledApps([heroic]), FakePinnedApps(),
                         [FakeLibrary("Heroic", hades.games)])
        offer = adder.offer()
        assert [c.key for c in offer.others] == ["com.heroicgameslauncher.hgl"]

    def test_the_home_screen_leaves_out_a_hidden_library_the_picker_keeps_it(self):
        from domain.provisioning.library_arrangement import LibraryArrangement
        from tests.test_library_arrangement import FakePreference
        arrangement = LibraryArrangement(FakePreference(order=["Heroic", "Steam"], hidden=["Steam"]),
                                         ["Steam", "Heroic"])
        adder = AppAdder(FakeInstalledApps([]), FakePinnedApps(),
                         [FakeLibrary("Steam", [_game("1", "Cyberpunk")]),
                          FakeLibrary("Heroic", [_game("2", "Hades")])], arrangement)
        assert [shelf.launcher for shelf in adder.shelves()] == ["Heroic"]
        assert [shelf.launcher for shelf in adder.offer().libraries] == ["Heroic", "Steam"]

    def test_without_a_scanner_of_installed_apps_the_starters_are_still_offered(self):
        starters = [_installed("steam", "Steam", "steam")]
        offer = AppAdder(None, FakePinnedApps(), [self._recommended(starters)]).offer()
        assert (offer.libraries, offer.others) == ([GameShelf(RECOMMENDED, starters)], [])

    def test_a_library_game_pinned_from_its_shortcut_counts_as_pinned(self):
        adder = self._adder(libraries=[FakeLibrary("Steam", [_game("1", "Cyberpunk")])])
        game = adder.offer().libraries[1].games[0]
        existing = [App(name="Cyberpunk", command="steam", args=("steam://rungameid/1",))]
        assert adder.is_pinned(game, existing)

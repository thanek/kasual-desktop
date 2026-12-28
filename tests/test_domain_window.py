"""Tests for domain.Window matching and recall-trigger inheritance.

Pure rules, no Qt/KWin/proc — the process-parent lookup is injected.
"""

from domain.catalog.app import App, heroic_game_identity, lutris_game_identity
from domain.catalog.target import AddTileTarget, AppTarget, WindowTarget, target_at_index
from domain.catalog.window import Window
from domain.catalog.window_rules import (
    active_window_not_owned_by, app_window_present,
    external_windows, is_app_running, resolve_recall_trigger,
)
from domain.input.vocabulary import GlobalTrigger, Trigger


def _win(resource_class="", desktop_file="", pid=0, game_identity=""):
    return Window(id="w", title="t", pid=pid, game_identity=game_identity,
                  resource_class=resource_class, desktop_file=desktop_file)


class TestMatchesApp:
    def test_resource_class_match_case_insensitive(self):
        app = App(name="Steam", command="steam")
        assert _win(resource_class="Steam").matches_app(app) is True

    def test_desktop_file_basename_match(self):
        app = App(name="Firefox", command="/usr/bin/firefox")
        assert _win(desktop_file="firefox.desktop").matches_app(app) is True

    def test_no_match(self):
        app = App(name="Steam", command="steam")
        assert _win(resource_class="gedit", desktop_file="org.gnome.gedit").matches_app(app) is False

    def test_wm_class_match_when_command_differs(self):
        # A pinned tile whose command (konsole) differs from the window class
        # (org.kde.konsole) matches via its carried StartupWMClass.
        app = App(name="Konsole", command="konsole", wm_class="org.kde.konsole")
        assert _win(resource_class="org.kde.konsole").matches_app(app) is True
        assert _win(desktop_file="org.kde.konsole.desktop").matches_app(app) is True

    def test_wm_class_match_case_insensitive(self):
        app = App(name="Konsole", command="konsole", wm_class="Org.KDE.Konsole")
        assert _win(resource_class="org.kde.konsole").matches_app(app) is True

    def test_command_basename_still_matches_without_wm_class(self):
        app = App(name="Firefox", command="firefox")
        assert _win(resource_class="firefox").matches_app(app) is True

    def test_empty_window_does_not_match(self):
        app = App(name="Steam", command="steam")
        assert _win().matches_app(app) is False

    def test_steam_game_matches_only_its_own_app_window(self):
        # A `steam steam://rungameid/<id>` tile is identified by steam_app_<id>,
        # not the shared `steam` client window.
        witcher = App(name="Wiedźmin 3", command="steam",
                      args=("steam://rungameid/292030",))
        assert _win(resource_class="steam_app_292030").matches_app(witcher) is True
        # The Steam client window must NOT light up a game tile…
        assert _win(resource_class="steam").matches_app(witcher) is False
        # …and a different game's window must not either.
        assert _win(resource_class="steam_app_379430").matches_app(witcher) is False

    def test_steam_bigpicture_tile_matches_the_client_window(self):
        # The Steam launcher tile keeps the plain `steam` identity.
        steam = App(name="Steam", command="steam",
                    args=("steam://open/bigpicture",))
        assert _win(resource_class="steam").matches_app(steam) is True
        assert _win(resource_class="steam_app_292030").matches_app(steam) is False

    def test_a_heroic_game_does_not_claim_the_heroic_window(self):
        game = App(name="Hades", command="heroic",
                   args=("--no-gui", "heroic://launch?appName=Min&runner=legendary"))
        assert _win(resource_class="heroic").matches_app(game) is False

    def test_a_heroic_game_claims_the_window_marked_with_its_app_name(self):
        game = App(name="Hades", command="heroic",
                   args=("--no-gui", "heroic://launch?appName=Min&runner=legendary"))
        assert _win(resource_class="steam_app_0", game_identity=heroic_game_identity("Min")).matches_app(game) is True
        assert _win(resource_class="steam_app_0", game_identity=heroic_game_identity("Sugar")).matches_app(game) is False

    def test_a_lutris_game_does_not_claim_the_lutris_window(self):
        game = App(name="The Witcher", command="lutris", args=("lutris:rungameid/1",))
        assert _win(resource_class="net.lutris.lutris").matches_app(game) is False
        assert _win(resource_class="lutris").matches_app(game) is False

    def test_a_lutris_game_claims_the_window_marked_with_its_name(self):
        game = App(name="The Witcher", command="flatpak",
                   args=("run", "net.lutris.Lutris", "lutris:rungameid/1"))
        assert _win(game_identity=lutris_game_identity("The Witcher")).matches_app(game) is True
        assert _win(game_identity=lutris_game_identity("Gothic")).matches_app(game) is False

    def test_the_heroic_tile_matches_the_heroic_window(self):
        heroic = App(name="Heroic", command="heroic", args=("--fullscreen",))
        assert _win(resource_class="heroic").matches_app(heroic) is True


class TestExternalWindows:
    """Which open windows deserve a dynamic tile (not already a static app tile)."""

    APPS = [App(name="Steam", command="steam")]

    def _never_owned(self, w):
        return False

    def test_unmatched_window_is_external(self):
        win = _win(resource_class="gedit", pid=9999)
        assert external_windows([win], self.APPS, self._never_owned) == [win]

    def test_window_matching_an_app_is_not_external(self):
        win = _win(resource_class="Steam", pid=9999)
        assert external_windows([win], self.APPS, self._never_owned) == []

    def test_window_owned_by_running_group_is_not_external(self):
        win = _win(resource_class="mystery", pid=9999)
        assert external_windows([win], self.APPS, lambda w: True) == []

    def test_pid_zero_window_is_always_external(self):
        # Even matching an app's class, a pid==0 window still earns a tile.
        win = _win(resource_class="Steam", pid=0)
        assert external_windows([win], self.APPS, self._never_owned) == [win]

    def test_preserves_order_and_filters_mix(self):
        ext1 = _win(resource_class="gedit", pid=1)
        managed = _win(resource_class="Steam", pid=2)
        ext2 = _win(resource_class="vlc", pid=3)
        assert external_windows([ext1, managed, ext2], self.APPS, self._never_owned) == [ext1, ext2]


class TestIsAppRunning:
    """The domain definition of "running" for a static app tile."""

    def test_running_by_process(self):
        apps = [App(name="Firefox", command="firefox")]
        assert is_app_running(0, apps, [], lambda i: True) is True

    def test_running_by_window_when_process_dead(self):
        apps = [App(name="Firefox", command="firefox")]
        win = _win(resource_class="firefox", pid=9)
        assert is_app_running(0, apps, [win], lambda i: False) is True

    def test_not_running_without_process_or_window(self):
        apps = [App(name="Firefox", command="firefox")]
        assert is_app_running(0, apps, [], lambda i: False) is False

    def test_steam_game_ignores_shared_process(self):
        # The tracked process is the shared Steam client (is_process_running
        # True) — the game tile is only "running" while its own window exists.
        witcher = App(name="Wiedźmin 3", command="steam",
                      args=("steam://rungameid/292030",))
        assert is_app_running(0, [witcher], [], lambda i: True) is False

    def test_steam_game_running_when_its_window_present(self):
        witcher = App(name="Wiedźmin 3", command="steam",
                      args=("steam://rungameid/292030",))
        game = _win(resource_class="steam_app_292030", pid=200)
        client = _win(resource_class="steam", pid=100)
        assert is_app_running(0, [witcher], [client], lambda i: True) is False
        assert is_app_running(0, [witcher], [game, client], lambda i: True) is True

    def test_out_of_range_is_not_running(self):
        assert is_app_running(5, [], [], lambda i: True) is False


class TestActiveWindowNotOwnedBy:
    """What is in front that the foreground app did not put there — a Steam game
    while Steam is the tile."""

    STEAM = App(name="Steam", command="steam")

    def test_a_window_of_something_else(self):
        game = Window(id="g", title="Game", pid=200, active=True, fullscreen=True,
                      resource_class="steam_app_1")
        assert active_window_not_owned_by([game], self.STEAM) == game

    def test_a_window_that_merely_covers_the_screen_counts(self):
        game = Window(id="g", title="Game", pid=200, active=True, covers_screen=True,
                      resource_class="steam_app_1")
        assert active_window_not_owned_by([game], self.STEAM) == game

    def test_a_game_with_a_tile_of_its_own_is_still_not_steams(self):
        """Whether the player pinned a tile for the game cannot decide what the Home
        Overlay is about — it was Steam that put this window on the screen either way."""
        pinned = App(name="Kingdom Come", command="steam",
                     args=("steam://rungameid/379430",))
        game = Window(id="g", title="Kingdom Come", pid=200, active=True,
                      fullscreen=True, resource_class="steam_app_379430")
        assert active_window_not_owned_by([game], self.STEAM) == game
        assert active_window_not_owned_by([game], pinned) is None

    def test_a_focused_window_that_holds_no_screen_is_not_ours(self):
        """The launched app never took focus and the user's terminal has it. Adopting
        it would let the Home Overlay offer to close the terminal."""
        terminal = Window(id="t", title="xis@host: ~", pid=300, active=True,
                          resource_class="gnome-terminal-server")
        assert active_window_not_owned_by([terminal], self.STEAM) is None

    def test_the_foregrounds_own_window(self):
        own = Window(id="s", title="Steam", pid=100, active=True, fullscreen=True,
                     resource_class="steam")
        assert active_window_not_owned_by([own], self.STEAM) is None

    def test_no_active_window(self):
        win = Window(id="g", title="Game", pid=200, active=False, fullscreen=True,
                     resource_class="steam_app_1")
        assert active_window_not_owned_by([win], self.STEAM) is None

    def test_active_pid_zero_window_is_ignored(self):
        win = Window(id="g", title="Game", pid=0, active=True, fullscreen=True,
                     resource_class="steam_app_1")
        assert active_window_not_owned_by([win], self.STEAM) is None

    def test_picks_active_among_many(self):
        bg   = Window(id="s", title="Steam", pid=100, active=False, resource_class="steam")
        game = Window(id="g", title="Game", pid=200, active=True, fullscreen=True,
                      resource_class="steam_app_1")
        assert active_window_not_owned_by([bg, game], self.STEAM) == game


class TestAppWindowPresent:
    """Has a just-launched app already mapped a window? (defer-hide rule)."""

    APP = App(name="Foo", command="/usr/bin/foo")   # command_basename == "foo"

    def test_present_by_owned_pid_subtree(self):
        win = Window(id="w", title="t", pid=1001)
        assert app_window_present([win], self.APP, {1000, 1001}) is True

    def test_present_by_resource_class(self):
        win = Window(id="w", title="t", pid=9, resource_class="foo")
        assert app_window_present([win], self.APP, set()) is True

    def test_present_by_desktop_file(self):
        win = Window(id="w", title="t", pid=9, desktop_file="foo.desktop")
        assert app_window_present([win], self.APP, set()) is True

    def test_absent_when_neither_pid_nor_identity(self):
        win = Window(id="w", title="t", pid=9, resource_class="bar", desktop_file="baz.desktop")
        assert app_window_present([win], self.APP, set()) is False

    def test_absent_with_no_windows(self):
        assert app_window_present([], self.APP, {1000}) is False


class TestTargetAtIndex:
    """Foreground Target at a tile position: static apps, then the synthetic
    add-app tile that ends the pinned section, then the open windows."""

    APPS = [App(name="Steam", command="steam"), App(name="Firefox", command="firefox")]
    WINS = [Window(id="w1", title="Doc", pid=1000),
            Window(id="w2", title="Video", pid=2000)]

    def _no_trigger(self, pid):
        return GlobalTrigger.NOT_CHOSEN

    def test_static_index_yields_app_target(self):
        assert target_at_index(1, self.APPS, self.WINS, self._no_trigger) == \
            AppTarget(index=1, app_id="", name="Firefox")

    def test_position_after_apps_is_the_add_tile(self):
        # index 2 == right after the 2 static apps → the [＋] add-app tile.
        assert target_at_index(2, self.APPS, self.WINS, self._no_trigger) == AddTileTarget()

    def test_dynamic_index_yields_window_target(self):
        # index 3 == first window (after 2 apps + the add tile).
        assert target_at_index(3, self.APPS, self.WINS, self._no_trigger) == \
            WindowTarget(window_id="w1", name="Doc", trigger=GlobalTrigger.NOT_CHOSEN, pid=1000)

    def test_window_target_carries_resolved_trigger(self):
        trigger_for = lambda pid: Trigger.HOME_HOLD if pid == 2000 else GlobalTrigger.NOT_CHOSEN
        target = target_at_index(4, self.APPS, self.WINS, trigger_for)  # w2, pid 2000
        assert target == WindowTarget(
            window_id="w2", name="Video", trigger=Trigger.HOME_HOLD, pid=2000)

    def test_out_of_range_yields_none(self):
        assert target_at_index(5, self.APPS, self.WINS, self._no_trigger) is None

    def test_add_tile_is_the_sole_position_when_empty(self):
        # An empty catalog still has the add tile at position 0 (the start point
        # after provisioning); only beyond it is out of range.
        assert target_at_index(0, [], [], self._no_trigger) == AddTileTarget()
        assert target_at_index(1, [], [], self._no_trigger) is None


class TestResolveRecallTrigger:
    def _app(self, trigger):
        return App(name="A", command="a", recall_menu_trigger=trigger)

    def test_pid_zero_defaults_to_click(self):
        assert resolve_recall_trigger(0, {}, lambda p: None) == GlobalTrigger.NOT_CHOSEN

    def test_direct_owner(self):
        apps = {1000: self._app(Trigger.HOME_HOLD)}
        assert resolve_recall_trigger(1000, apps, lambda p: None) == Trigger.HOME_HOLD

    def test_inherits_through_parent_chain(self):
        apps = {1000: self._app(Trigger.HOME_HOLD)}
        parent = {2000: 1000}.get
        assert resolve_recall_trigger(2000, apps, parent) == Trigger.HOME_HOLD

    def test_unowned_defaults_to_click(self):
        assert resolve_recall_trigger(7777, {}, lambda p: None) == GlobalTrigger.NOT_CHOSEN

    def test_stops_on_cycle(self):
        # A parent cycle must terminate (visited guard), defaulting to the global setting.
        parent = {5: 6, 6: 5}.get
        assert resolve_recall_trigger(5, {}, parent) == GlobalTrigger.NOT_CHOSEN

    def test_stops_at_pid_1(self):
        # Walking up to init (pid 1) without an owner → the global setting, no infinite loop.
        parent = {10: 1}.get
        assert resolve_recall_trigger(10, {}, parent) == GlobalTrigger.NOT_CHOSEN

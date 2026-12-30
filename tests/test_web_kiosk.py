from dataclasses import replace

from domain.catalog.app import App
from domain.catalog.web_kiosk import (
    PAD_EXTENSION_VARIABLE, WALLPAPER_VARIABLE, WINDOW_CLASS_VARIABLE, kiosk_launch_env, kiosk_window_class,
)
from domain.catalog.window import Window
from domain.provisioning.catalog import with_bundled_identity

KIOSK = "/usr/share/kasual-desktop/apps/web/web.sh"


def kiosk(*args: str) -> App:
    return App(name="tile", command=KIOSK, args=args, wm_class="kasual-vod")


def window_of_class(resource_class: str) -> Window:
    return Window(id="w", title="", resource_class=resource_class, pid=42)


class TestWindowClass:
    def test_a_kiosk_without_an_address_is_the_web_browser(self):
        assert kiosk_window_class(()) == "kasual-web"

    def test_a_kiosk_with_an_address_is_named_after_its_site(self):
        assert kiosk_window_class(("https://www.netflix.com",)) == "kasual-web-netflix-com"

    def test_the_port_and_path_do_not_count(self):
        assert kiosk_window_class(("http://127.0.0.1:47613/page",)) == "kasual-web-127-0-0-1"

    def test_an_address_without_a_scheme_still_names_the_site(self):
        assert kiosk_window_class(("disneyplus.com",)) == "kasual-web-disneyplus-com"


class TestTilesOfTheSameKiosk:
    def test_each_tile_lights_up_only_for_its_own_window(self):
        browser, netflix = kiosk(), kiosk("https://www.netflix.com")
        browser_window = window_of_class("kasual-web")

        assert browser_window.matches_app(browser)
        assert not browser_window.matches_app(netflix)

    def test_a_window_of_the_old_shared_class_belongs_to_no_tile(self):
        assert not window_of_class("kasual-vod").matches_app(kiosk())

    def test_a_tile_written_with_the_shared_class_gets_its_own(self):
        assert with_bundled_identity(kiosk("https://www.netflix.com")).wm_class == "kasual-web-netflix-com"

    def test_the_kiosk_learns_its_window_class_at_launch(self):
        assert kiosk_launch_env(kiosk().kiosk_window_class) == {WINDOW_CLASS_VARIABLE: "kasual-web"}

    def test_other_apps_get_no_window_class_to_launch_with(self):
        assert kiosk_launch_env(App(name="x", command="konsole").kiosk_window_class) == {}

    def test_the_kiosk_gets_the_wallpaper_to_put_behind_its_bookmarks(self):
        env = kiosk_launch_env(kiosk().kiosk_window_class, lambda: "/run/wallpaper.jpg")
        assert env[WALLPAPER_VARIABLE] == "/run/wallpaper.jpg"

    def test_the_kiosk_gets_the_extension_its_profile_needs(self):
        env = kiosk_launch_env(kiosk().kiosk_window_class, pad_extension_for_the_profile=lambda: "/kd/pad.xpi")
        assert env[PAD_EXTENSION_VARIABLE] == "/kd/pad.xpi"

    def test_no_wallpaper_is_saved_for_other_apps(self):
        saved = []
        kiosk_launch_env(App(name="x", command="konsole").kiosk_window_class, lambda: saved.append("saved"))
        assert saved == []


class TestTilesOfEarlierVersions:
    def test_a_tile_of_the_vod_kiosk_runs_the_web_kiosk(self):
        earlier = App(name="Netflix", command="/usr/share/kasual-desktop/apps/vod/vod.sh",
                      args=("https://www.netflix.com",), wm_class="kasual-vod")

        app = with_bundled_identity(earlier)

        assert app.command == KIOSK
        assert app.wm_class == "kasual-web-netflix-com"

    def test_a_youtube_tile_of_the_former_app_opens_the_kiosk(self):
        app = with_bundled_identity(App(
            name="YouTube", command="/usr/share/kasual-desktop/apps/yt/yt.sh", wm_class="kasual-youtube"))

        assert (app.command, app.args) == (KIOSK, ("https://www.youtube.com/tv",))
        assert app.wm_class == "kasual-web-youtube-com"

    def test_a_youtube_tile_of_the_former_app_opens_the_kiosk_on_windows(self):
        python = r"C:\kd\python\pythonw.exe"
        app = with_bundled_identity(App(name="YouTube", command=python, args=(r"C:\kd\apps\yt\src\yt.py",)))

        assert (app.command, app.args) == (python, (r"C:\kd\apps\web\web.py", "https://www.youtube.com/tv"))
        assert app.wm_class == "kasual-web-youtube-com"

    def test_a_service_tile_in_its_former_default_color_wears_the_current_one(self):
        earlier = replace(kiosk("https://www.hbomax.com"), color="#5822b4")

        assert with_bundled_identity(earlier).color == "#000000"

    def test_a_service_tile_keeps_the_color_chosen_for_it(self):
        chosen = replace(kiosk("https://www.hbomax.com"), color="#DC2626")

        assert with_bundled_identity(chosen).color == "#DC2626"

    def test_the_former_color_of_one_service_means_nothing_on_another_tile(self):
        netflix = replace(kiosk("https://www.netflix.com"), color="#5822b4")

        assert with_bundled_identity(netflix).color == "#5822b4"

    def test_a_script_of_the_same_name_elsewhere_stays_put(self):
        elsewhere = App(name="mine", command="/home/me/bin/vod.sh")

        assert with_bundled_identity(elsewhere).command == "/home/me/bin/vod.sh"


class TestTilesOnWindows:
    PYTHON = r"C:\kd\venv\Scripts\pythonw.exe"
    SCRIPT = r"C:\kd\apps\web\web.py"

    def tile(self, *args: str) -> App:
        return App(name="tile", command=self.PYTHON, args=(self.SCRIPT, *args))

    def test_the_interpreter_running_the_kiosk_script_is_a_kiosk(self):
        assert self.tile().kiosk_window_class == "kasual-web"
        assert self.tile("https://www.netflix.com").window_match_keys == ("kasual-web-netflix-com",)

    def test_the_interpreter_running_something_else_is_not(self):
        assert not App(name="x", command=self.PYTHON, args=(r"C:\kd\apps\file_browser\src\file_browser.py",)).is_web_kiosk
        assert not App(name="x", command=self.PYTHON).is_web_kiosk

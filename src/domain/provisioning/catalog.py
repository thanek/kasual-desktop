"""The starter apps offered on first run. Names are the canonical English strings
the view translates; bundled launchers are always offered, system apps only when
discovery finds their command."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import PurePath, PurePosixPath, PureWindowsPath

from domain.catalog.app import App
from domain.catalog.web_kiosk import WEB_KIOSK_LAUNCHER, kiosk_window_class, runs_windows_python
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import AppDiscovery
from domain.provisioning.heroic_games import HEROIC_FULLSCREEN
from domain.provisioning.steam_games import STEAM_IN_BIG_PICTURE


# What Kasual Desktop's own apps announce themselves as (their Wayland app_id). Keyed 
# by the launcher that starts them, because that is all a tile records about them.
BUNDLED_WM_CLASS = {
    "file_browser.sh": "kasual-file-browser",
}
BUNDLED_LAUNCHERS = frozenset({*BUNDLED_WM_CLASS, WEB_KIOSK_LAUNCHER})
BUNDLED_SCRIPT_WM_CLASS = {
    "file_browser.py": BUNDLED_WM_CLASS["file_browser.sh"],
}


@dataclass(frozen=True)
class StreamingService:
    key: str
    name: str
    url: str
    glyph: str
    color: str
    order: int
    icon_names: tuple[str, ...]
    earlier_color: str | None = None


YOUTUBE = StreamingService("youtube", "YouTube", "https://www.youtube.com/tv",
                           glyph="fa5b.youtube", color="#c0392b", order=30, icon_names=("youtube",))
STREAMING_SERVICES = (
    YOUTUBE,
    StreamingService("netflix", "Netflix", "https://www.netflix.com",
                     glyph="fa5s.film", color="#e50914", order=35, icon_names=("netflix",)),
    StreamingService("prime_video", "Prime Video", "https://www.primevideo.com",
                     glyph="fa5b.amazon", color="#1a98ff", order=36,
                     icon_names=("primevideo", "prime-video", "amazon-prime-video")),
    StreamingService("apple_tv", "Apple TV", "https://tv.apple.com",
                     glyph="fa5b.apple", color="#6e6e73", order=37,
                     icon_names=("appletv", "apple-tv"), earlier_color="#a2aaad"),
    StreamingService("hbo_max", "HBO Max", "https://www.hbomax.com",
                     glyph="fa5s.tv", color="#000000", order=38,
                     icon_names=("hbomax", "hbo-max"), earlier_color="#5822b4"),
    StreamingService("canal_plus", "Canal+", "https://www.canalplus.com",
                     glyph="fa5s.plus", color="#000000", order=39,
                     icon_names=("canalplus", "canal-plus", "mycanal"), earlier_color="#111111"),
    StreamingService("disney_plus", "Disney+", "https://www.disneyplus.com",
                     glyph="fa5s.magic", color="#113ccf", order=40,
                     icon_names=("disneyplus", "disney-plus")),
)


_EARLIER_WEB_KIOSK = PurePosixPath("vod", "vod.sh")
_WEB_KIOSK = PurePosixPath("web", WEB_KIOSK_LAUNCHER)
_WEB_KIOSK_ON_WINDOWS = PureWindowsPath("web", "web.py")
_EARLIER_YOUTUBE = PurePosixPath("yt", "yt.sh")
_EARLIER_YOUTUBE_ON_WINDOWS = PureWindowsPath("yt", "src", "yt.py")


def with_the_current_web_kiosk(app: App) -> App:
    launcher = PurePosixPath(app.command)
    if launcher.parts[-2:] != _EARLIER_WEB_KIOSK.parts:
        return app
    return replace(app, command=str(launcher.parent.parent / _WEB_KIOSK))


def with_youtube_in_the_web_kiosk(app: App) -> App:
    if PurePosixPath(app.command).parts[-2:] == _EARLIER_YOUTUBE.parts:
        kiosk = PurePosixPath(app.command).parent.parent / _WEB_KIOSK
        return replace(app, command=str(kiosk), args=(YOUTUBE.url,))
    script = PureWindowsPath(app.args[0]) if app.args else PureWindowsPath()
    if script.parts[-3:] == _EARLIER_YOUTUBE_ON_WINDOWS.parts:
        kiosk = script.parents[2] / _WEB_KIOSK_ON_WINDOWS
        return replace(app, args=(str(kiosk), YOUTUBE.url))
    return app


def _with_the_current_service_color(app: App) -> App:
    recolored = next((service for service in STREAMING_SERVICES
                      if service.earlier_color == app.color
                      and kiosk_window_class((service.url,)) == app.kiosk_window_class), None)
    return app if recolored is None else replace(app, color=recolored.color)


def is_bundled(command: str) -> bool:
    return PurePath(command).name in BUNDLED_LAUNCHERS


def script_wm_class(arguments: Sequence[str]) -> str | None:
    """The identity of the bundled app an interpreter runs, from the arguments it was given."""
    script = PureWindowsPath(arguments[0]).name if arguments else ""
    return BUNDLED_SCRIPT_WM_CLASS.get(script)


def _bundled_wm_class(app: App) -> str | None:
    if runs_windows_python(app.command):
        return script_wm_class(app.args)
    return BUNDLED_WM_CLASS.get(app.command_basename)


def with_bundled_identity(app: App) -> App:
    """Tiles provisioned before Kasual Desktop's own apps announced an app_id carry no
    StartupWMClass, so those apps' windows look foreign to Kasual — it would offer to
    close "the window" rather than the app. Their identity is known; fill it in."""
    app = with_youtube_in_the_web_kiosk(with_the_current_web_kiosk(app))
    if app.is_web_kiosk:
        return replace(_with_the_current_service_color(app), wm_class=app.kiosk_window_class)
    wm_class = _bundled_wm_class(app)
    if app.wm_class or wm_class is None:
        return app
    return replace(app, wm_class=wm_class)


def _with_real_icon(discovery: AppDiscovery, app: App, icon_names: tuple[str, ...]) -> App:
    found = discovery.system_icon(icon_names)
    return replace(app, icon_theme=found) if found else app


def web_kiosk_candidates(discovery: AppDiscovery, command: str,
                         args: tuple[str, ...] = ()) -> list[CandidateApp]:
    services = [
        CandidateApp(
            key=service.key,
            app=_with_real_icon(discovery, App(
                name=service.name,
                command=command,
                args=(*args, service.url),
                wm_class=kiosk_window_class((service.url,)),
                icon=service.glyph,
                color=service.color,
            ), service.icon_names),
            order=service.order,
            default_selected=True,
        )
        for service in STREAMING_SERVICES
    ]
    browser = CandidateApp(
        key="web_browser",
        app=_with_real_icon(discovery, App(
            name="Firefox",
            command=command,
            args=args,
            wm_class=kiosk_window_class(()),
            icon="fa5b.firefox",
            color="#e66000",
        ), ("firefox", "internet-web-browser", "internet")),
        order=41,
        default_selected=True,
        stands_in_for=("firefox",),
    )
    return [*services, browser]


def starter_candidates(discovery: AppDiscovery, bundled_base: str) -> list[CandidateApp]:
    """Build the ordered starter list, filtering system apps by availability."""
    def with_real_icon(app: App, *icon_names: str) -> App:
        return _with_real_icon(discovery, app, icon_names)

    candidates: list[CandidateApp] = [
        CandidateApp(
            key="files",
            app=App(
                name="File Browser",
                command=f"{bundled_base}/apps/file_browser/file_browser.sh",
                wm_class=BUNDLED_WM_CLASS["file_browser.sh"],
                icon="fa5s.folder-open",
                color="#5e81ac",
            ),
            order=42,
            default_selected=True,
        ),
    ]

    if discovery.runs_the_web_kiosk():
        candidates += web_kiosk_candidates(discovery, f"{bundled_base}/apps/web/web.sh")

    if discovery.is_available("steam"):
        candidates.append(CandidateApp(
            key="steam",
            app=with_real_icon(STEAM_IN_BIG_PICTURE, "steam"),
            order=10,
            default_selected=True,
        ))

    if discovery.is_available("heroic"):
        candidates.append(CandidateApp(
            key="heroic",
            app=with_real_icon(HEROIC_FULLSCREEN, "com.heroicgameslauncher.hgl", "heroic"),
            order=20,
            default_selected=True,
        ))

    return candidates


def pinned_index(candidate: CandidateApp, existing: Sequence[App]) -> int | None:
    identity = _launch_identity(candidate.app)
    return next((index for index, app in enumerate(existing)
                 if _launch_identity(app) == identity), None)


def is_pinned(candidate: CandidateApp, existing: Sequence[App]) -> bool:
    return pinned_index(candidate, existing) is not None


def _launch_identity(app: App) -> tuple[str, tuple[str, ...]]:
    command = app.command_basename if app.command_basename in BUNDLED_LAUNCHERS else app.command
    return (command, tuple(app.args))


# Gaming launchers surfaced first (KD is gamepad-first); matched against a
# candidate's key or command basename. Order here is the shown order.
_WELL_KNOWN: tuple[str, ...] = (
    "steam", "com.valvesoftware.Steam",
    "heroic", "com.heroicgameslauncher.hgl",
    "lutris", "net.lutris.Lutris",
    "bottles", "com.usebottles.bottles",
    "prismlauncher", "org.prismlauncher.PrismLauncher",
    "com.gog.Galaxy", "legendary",
    "epic-games-launcher", "gog-galaxy", "ubisoft-connect", "ea", "battle.net", "playnite",
    "discord", "com.discordapp.Discord",
)


def order_for_adding(candidates: Sequence[CandidateApp]) -> list[CandidateApp]:
    """Well-known launchers first (in listed order), then the rest by name."""
    rank = {key: i for i, key in enumerate(_WELL_KNOWN)}

    def known_rank(c: CandidateApp) -> int | None:
        if c.key in rank:
            return rank[c.key]
        return rank.get(c.app.command_basename)

    well = sorted((c for c in candidates if known_rank(c) is not None), key=known_rank)
    rest = sorted((c for c in candidates if known_rank(c) is None),
                  key=lambda c: c.app.name.casefold())
    return well + rest

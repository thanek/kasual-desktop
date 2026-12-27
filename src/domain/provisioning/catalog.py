"""The starter apps offered on first run. Names are the canonical English strings
the view translates; bundled launchers are always offered, system apps only when
discovery finds their command."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import PurePath, PurePosixPath, PureWindowsPath

from domain.catalog.app import App
from domain.catalog.web_kiosk import kiosk_window_class
from domain.input.vocabulary import Trigger
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import AppDiscovery
from domain.provisioning.heroic_games import HEROIC
from domain.provisioning.steam_games import STEAM


# What Kasual Desktop's own apps announce themselves as (their Wayland app_id). Keyed 
# by the launcher that starts them, because that is all a tile records about them.
BUNDLED_WM_CLASS = {
    "file_browser.sh": "kasual-file-browser",
    "yt.sh":           "kasual-youtube",
}
BUNDLED_LAUNCHERS = frozenset({*BUNDLED_WM_CLASS, "web.sh"})
BUNDLED_SCRIPT_WM_CLASS = {
    "file_browser.py": BUNDLED_WM_CLASS["file_browser.sh"],
    "yt.py":           BUNDLED_WM_CLASS["yt.sh"],
}
_WINDOWS_INTERPRETERS = frozenset({"python.exe", "pythonw.exe"})


@dataclass(frozen=True)
class StreamingService:
    key: str
    name: str
    url: str
    glyph: str
    color: str
    order: int
    icon_names: tuple[str, ...]


STREAMING_SERVICES = (
    StreamingService("netflix", "Netflix", "https://www.netflix.com",
                     glyph="fa5s.film", color="#e50914", order=35, icon_names=("netflix",)),
    StreamingService("prime_video", "Prime Video", "https://www.primevideo.com",
                     glyph="fa5b.amazon", color="#1a98ff", order=36,
                     icon_names=("primevideo", "prime-video", "amazon-prime-video")),
    StreamingService("apple_tv", "Apple TV", "https://tv.apple.com",
                     glyph="fa5b.apple", color="#a2aaad", order=37,
                     icon_names=("appletv", "apple-tv")),
)


_EARLIER_WEB_KIOSK = PurePosixPath("vod", "vod.sh")
_WEB_KIOSK = PurePosixPath("web", "web.sh")


def with_the_current_web_kiosk(app: App) -> App:
    launcher = PurePosixPath(app.command)
    if launcher.parts[-2:] != _EARLIER_WEB_KIOSK.parts:
        return app
    return replace(app, command=str(launcher.parent.parent / _WEB_KIOSK))


def is_bundled(command: str) -> bool:
    return PurePath(command).name in BUNDLED_LAUNCHERS


def script_wm_class(arguments: Sequence[str]) -> str | None:
    """The identity of the bundled app an interpreter runs, from the arguments it was given."""
    script = PureWindowsPath(arguments[0]).name if arguments else ""
    return BUNDLED_SCRIPT_WM_CLASS.get(script)


def _bundled_wm_class(app: App) -> str | None:
    if PureWindowsPath(app.command).name.lower() in _WINDOWS_INTERPRETERS:
        return script_wm_class(app.args)
    return BUNDLED_WM_CLASS.get(app.command_basename)


def with_bundled_identity(app: App) -> App:
    """Tiles provisioned before Kasual Desktop's own apps announced an app_id carry no
    StartupWMClass, so those apps' windows look foreign to Kasual — it would offer to
    close "the window" rather than the app. Their identity is known; fill it in."""
    app = with_the_current_web_kiosk(app)
    if app.is_web_kiosk:
        return replace(app, wm_class=app.kiosk_window_class)
    wm_class = _bundled_wm_class(app)
    if app.wm_class or wm_class is None:
        return app
    return replace(app, wm_class=wm_class)


def starter_candidates(discovery: AppDiscovery, bundled_base: str) -> list[CandidateApp]:
    """Build the ordered starter list, filtering system apps by availability."""
    def with_real_icon(app: App, *icon_names: str) -> App:
        found = discovery.system_icon(icon_names)
        return replace(app, icon_theme=found) if found else app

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
            order=40,
            default_selected=True,
        ),
        CandidateApp(
            key="youtube",
            app=with_real_icon(App(
                name="YouTube",
                command=f"{bundled_base}/apps/yt/yt.sh",
                wm_class=BUNDLED_WM_CLASS["yt.sh"],
                icon="fa5b.youtube",
                color="#c0392b",
            ), "youtube"),
            order=30,
            default_selected=True,
        ),
    ]

    if discovery.runs_the_web_kiosk():
        web_kiosk = f"{bundled_base}/apps/web/web.sh"
        candidates += [
            CandidateApp(
                key=service.key,
                app=with_real_icon(App(
                    name=service.name,
                    command=web_kiosk,
                    args=(service.url,),
                    wm_class=kiosk_window_class((service.url,)),
                    icon=service.glyph,
                    color=service.color,
                ), *service.icon_names),
                order=service.order,
                default_selected=True,
            )
            for service in STREAMING_SERVICES
        ]
        candidates.append(CandidateApp(
            key="web_browser",
            app=with_real_icon(App(
                name="Firefox",
                command=web_kiosk,
                wm_class=kiosk_window_class(()),
                icon="fa5b.firefox",
                color="#e66000",
            ), "firefox", "internet-web-browser", "internet"),
            order=38,
            default_selected=True,
            stands_in_for=("firefox",),
        ))

    if discovery.is_available("steam"):
        candidates.append(CandidateApp(
            key="steam",
            app=with_real_icon(App(
                name="Steam",
                command="steam",
                args=("steam://open/bigpicture",),
                icon=STEAM.glyph,
                color=STEAM.color,
                recall_menu_trigger=Trigger.HOLD_1S,
                launch_hide_grace_ms=500,
                categories=("Game",),
            ), "steam"),
            order=10,
            default_selected=True,
        ))

    if discovery.is_available("heroic"):
        candidates.append(CandidateApp(
            key="heroic",
            app=with_real_icon(App(
                name="Heroic",
                command="heroic",
                args=("--fullscreen",),
                icon=HEROIC.glyph,
                color=HEROIC.color,
                recall_menu_trigger=Trigger.CLICK,
                categories=("Game",),
            ), "com.heroicgameslauncher.hgl", "heroic"),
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

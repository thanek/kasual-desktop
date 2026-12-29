"""Steam's own UI, read through the debugger its Chromium exposes, so every pad
press can be checked against what Steam says has the focus.

Load-bearing, none of it a guess:

* `.Focusable` and `aria-label` survive Steam's updates; the class names beside them
  are per-build hashes and must never be matched against.
* Big Picture is several CEF pages, so the focus is read from whichever holds it —
  `document.hasFocus()` says which.
* A game is identified by its appid, never its name: Big Picture localises labels,
  and a run matching English walks straight past `Wiedźmin 3: Dziki Gon`.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

from collections.abc import Callable
from dataclasses import dataclass
import websocket
from PyQt6.QtCore import QCoreApplication, QEventLoop

from tests.behavioral.harness import steam_controllers, timeouts, x11_focus
from tests.behavioral.harness.game import STEAM_DIR
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.session import Session
from tests.behavioral.harness.pads import VirtualPad
from tests.behavioral.harness.window_source import WindowSource

ENDPOINT = 'http://127.0.0.1:8080'

MAX_REPEATED_CONFIRMS = 2

MAX_HOME_ROW = 20   # games on Big Picture's home row before the run gives up

BIG_PICTURE_USER_AGENT = 'useragent=Valve%20Steam%20Gamepad'

# Big Picture's loading screens carry a handful of focusables, a drawn home as few as thirteen.
UI_IS_UP = 20

_JIGGLE_S = 2.0

# Steam's UI is localised, and the button is read by its name.
PLAY_LABELS = frozenset({'graj', 'zagraj', 'play'})

# Steam swaps Play for one of these when the game is not ready: the difference
# between "the pad never reached Play" and "there was no Play to reach".
NOT_READY_LABELS = {
    'wstrzymaj': 'the game is downloading or updating',
    'pause': 'the game is downloading or updating',
    'wznów': 'the game download is paused',
    'resume': 'the game download is paused',
    'zainstaluj': 'the game is not installed',
    'install': 'the game is not installed',
    'aktualizuj': 'the game needs an update before it can start',
    'update': 'the game needs an update before it can start',
}

# Steam reads this at startup, and only then.
CEF_FLAG = STEAM_DIR / '.cef-enable-remote-debugging'

_FOCUS_JS = """
(function () {
    function labelOf(node) {
        if (!node) return '';
        var label = node.getAttribute('aria-label');
        if (label) return label;
        var ids = node.getAttribute('aria-labelledby');
        if (ids) {
            return ids.split(/\\s+/).map(function (id) {
                var target = document.getElementById(id);
                return target ? target.innerText : '';
            }).join(' ');
        }
        return '';
    }
    // gpfocus is Steam's own marker for the pad cursor; activeElement is the
    // fallback when Steam has not set it.
    var el = document.querySelector('.gpfocus') || document.activeElement;
    var name = el ? (labelOf(el) || el.innerText) : '';
    // The appid sits on the tile's panel, above what holds the focus.
    var appid = '';
    for (var node = el; node; node = node.parentElement) {
        var id = node.getAttribute ? node.getAttribute('data-id') : null;
        if (id && /^[0-9]+$/.test(id)) { appid = id; break; }
    }
    var tiles = 0;
    document.querySelectorAll('[data-id]').forEach(function (node) {
        if (/^[0-9]+$/.test(node.getAttribute('data-id'))) tiles++;
    });
    return JSON.stringify({
        hasFocus: document.hasFocus(),
        visibility: document.visibilityState,
        focusables: document.querySelectorAll('.Focusable').length,
        tiles: tiles,
        gpfocus: !!document.querySelector('.gpfocus'),
        label: String(name).replace(/\\s+/g, ' ').trim().slice(0, 120),
        appid: appid
    });
})()
"""


_WHERE_JS = """
(document.body.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 100)
"""


class SteamUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Focus:
    """Where Steam's pad cursor sits: the appid decides, the label only describes —
    it is localised, so it belongs in reports and nowhere near a comparison."""
    label: str
    appid: str

    def __str__(self) -> str:
        if self.label and self.appid:
            return f'{self.label!r} (app {self.appid})'
        if self.appid:
            return f'an unlabelled tile (app {self.appid})'
        return repr(self.label)


def _is_up(probe: dict) -> bool:
    return probe['focusables'] > UI_IS_UP or probe['tiles'] > 0


def _pump(seconds: float) -> None:
    """Sleep without going deaf: the window source's events arrive on Qt's event
    loop, and a plain sleep leaves its snapshots stale."""
    QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
    time.sleep(seconds)

_STEAM_SHOWS_ITS_MENU_S = 1.5


class CefDebugging:
    """The debug flag, put there for the run and taken away after it — an open debug
    port lets any local process drive Steam. One already there is not ours to
    remove."""

    def __init__(self) -> None:
        self._ours = False

    def enable(self) -> None:
        if CEF_FLAG.exists():
            return
        CEF_FLAG.parent.mkdir(parents=True, exist_ok=True)
        CEF_FLAG.touch()
        self._ours = True

    def restore(self) -> None:
        if self._ours and CEF_FLAG.exists():
            CEF_FLAG.unlink()
            self._ours = False
            print('  Steam CEF debug flag removed', flush=True)


class SteamUI:
    """Big Picture, over the DevTools Protocol: what has the focus, and nothing else.

    Read-only on purpose: driving Steam from here would prove something about its
    DOM instead of about the pad Kasual Desktop re-emits.
    """

    def __init__(self, endpoint: str = ENDPOINT) -> None:
        self._endpoint = endpoint
        self._connections: dict[str, websocket.WebSocket] = {}
        self._next_id = 0
        self._unreachable: Exception | None = None
        self.intro_ends_at = 0.0

    # ── the pages ────────────────────────────────────────────────────────────

    def _pages(self) -> list[dict]:
        # Toasts are pages too and report themselves focused while they are up.
        try:
            with urllib.request.urlopen(f'{self._endpoint}/json/list', timeout=2) as reply:
                pages = [t for t in json.load(reply)
                         if t.get('type') == 'page'
                         and not t.get('title', '').startswith('notificationtoasts')]
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            self._unreachable = exc
            return []
        self._unreachable = None
        return pages

    def _big_picture_pages(self) -> list[dict]:
        return [p for p in self._pages() if BIG_PICTURE_USER_AGENT in p.get('url', '')]

    def _connection(self, page: dict) -> websocket.WebSocket:
        url = page['webSocketDebuggerUrl']
        connection = self._connections.get(url)
        if connection is None:
            connection = websocket.create_connection(url, timeout=5)
            self._connections[url] = connection
        return connection

    def _evaluate(self, page: dict, expression: str) -> str:
        connection = self._connection(page)
        self._next_id += 1
        request_id = self._next_id
        connection.send(json.dumps({
            'id': request_id, 'method': 'Runtime.evaluate',
            'params': {'expression': expression, 'returnByValue': True},
        }))
        while True:
            message = json.loads(connection.recv())
            if message.get('id') != request_id:
                continue   # an event, not our answer
            result = message.get('result', {}).get('result', {})
            return str(result.get('value', ''))

    def close(self) -> None:
        for connection in self._connections.values():
            try:
                connection.close()
            except OSError:
                pass
        self._connections.clear()

    # ── waiting for it ───────────────────────────────────────────────────────

    def connect(self, timeout_s: float = timeouts.STEAM_UI) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if any(_is_up(self._probe(page)) for page in self._big_picture_pages()):
                self.intro_ends_at = time.monotonic() + timeouts.STEAM_INTRO
                return
            _pump(1.0)
        raise SteamUnavailable(
            f'no Big Picture UI on {self._endpoint} after {timeout_s:.0f}s — '
            f'{self._diagnosis()}')

    def _diagnosis(self) -> str:
        """What the debugger was saying when the wait ran out — a silent port and a
        Steam short of its UI fail the same way here, and blaming the flag for both
        sends the next run after the wrong thing."""
        pages = self._pages()
        if self._unreachable is not None:
            return (f'the debugger does not answer ({self._unreachable}) — was Steam '
                    'started with the CEF debug flag already in place?')
        if not pages:
            return 'the debugger answers, but Steam has no page open at all'
        if not self._big_picture_pages():
            titles = ', '.join(repr(page.get('title', '')) for page in pages)
            return (f'Steam is up in its desktop UI, not in Big Picture — its pages: '
                    f'{titles}')
        probed = sorted(((self._probe(page), page) for page in pages),
                        key=lambda pair: pair[0]['focusables'], reverse=True)
        seen = ', '.join(
            f'{page.get("title", "")!r}: {probe["focusables"]} focusable(s), '
            f'{probe["tiles"]} tile(s)'
            f'{", pad cursor" if probe["gpfocus"] else ""}'
            f'{", window focus" if probe["hasFocus"] else ""}'
            for probe, page in probed if probe['focusables'] or probe['tiles'])
        empty = sum(1 for probe, _ in probed
                    if not (probe['focusables'] or probe['tiles']))
        seen = ', '.join(filter(None, (seen, f'{empty} empty page(s)' if empty else '')))
        try:
            showing = self._evaluate(probed[0][1], _WHERE_JS)
        except (OSError, websocket.WebSocketException) as exc:
            showing = f'(unreadable: {exc})'
        return (f'the debugger answers and Steam has pages, but none carries a UI '
                f'(> {UI_IS_UP} focusables, or a tile to walk to) — {seen}; the '
                f'fullest one is showing {showing!r}')

    def _probe(self, page: dict) -> dict:
        try:
            return json.loads(self._evaluate(page, _FOCUS_JS))
        except (ValueError, OSError, websocket.WebSocketException):
            self._connections.pop(page['webSocketDebuggerUrl'], None)
            return {'hasFocus': False, 'focusables': 0, 'tiles': 0, 'gpfocus': False,
                    'label': '', 'appid': ''}

    # ── what it has focused ──────────────────────────────────────────────────

    def focused(self) -> Focus:
        """What Steam has focused, in whichever of its pages holds the focus.

        Empty when none does, which means Steam has not got the window focus and is
        ignoring the pad — answering from a page that merely *had* it is how a run
        comes to believe a press landed when it went nowhere.
        """
        for page in self._pages():
            probe = self._probe(page)
            if probe['hasFocus']:
                return Focus(probe['label'], probe.get('appid', ''))
        return Focus('', '')

    def focus(self) -> str:
        return self.focused().label

    def pages_focus(self) -> str:
        probed = [(page.get('title', ''), self._probe(page)) for page in self._pages()]
        return '; '.join(
            f'{title!r} hasFocus={probe["hasFocus"]} {probe.get("visibility", "?")}'
            for title, probe in probed) or 'no pages'

    def main_menu_is_open(self) -> bool:
        return any(self._probe(page).get('visibility') == 'visible' for page in self._pages()
                   if page.get('title', '').startswith('MainMenu'))

    def has_window_focus(self) -> bool:
        return any(self._probe(page)['hasFocus'] for page in self._pages())

    def where(self) -> str:
        """What the UI is showing, in its own words — for when a press went somewhere
        other than where the run believed."""
        for page in self._big_picture_pages():
            if _is_up(self._probe(page)):
                return self._evaluate(page, _WHERE_JS) or '(no Steam UI)'
        return '(no Steam UI)'

    def wait_focus_gained(self, timeout_s: float) -> bool:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.has_window_focus():
                return True
            _pump(0.5)
        return False

    def step(self, move: Callable[[], None]) -> Focus:
        """One press, and the focus it left behind."""
        move()
        _pump(0.4)   # the focus ring animates; read it once it has landed
        return self.focused()

    def step_past_the_intro(self, move: Callable[[], None]) -> Focus:
        """One press that lands, and the focus it left behind. The UI answers before
        its intro animation has played out, and a press during the animation only
        skips it, so a press that moved nothing is pressed again while it may still
        be playing."""
        before = self.focused()
        landed = self.step(move)
        if not before.label:
            before = landed
        while landed == before and time.monotonic() < self.intro_ends_at:
            landed = self.step(move)
        return landed

    def wait_focus_in(self, wanted: frozenset[str], timeout_s: float) -> str | None:
        """Wait for the focus to land on one of *wanted*. Steam's pages animate in, so
        the first thing focused after a press is not always the last."""
        deadline = time.monotonic() + timeout_s
        while True:
            focused = self.focus()
            if focused.strip().casefold() in wanted:
                return focused
            if time.monotonic() >= deadline:
                return None
            _pump(0.3)

    def seek_app(self, appid: str, move: Callable[[], None], max_steps: int) -> bool:
        """Press *move* until the focused tile is *appid*, reading it back each time.

        Gives up once the focus stops moving: the end of a row is silent, and a scan
        that presses on regardless is how a test launches the wrong game.
        """
        seen = self.focused()
        if seen.appid == appid:
            return True
        stuck = 0
        for _ in range(max_steps):
            landed = self.step(move)
            if landed.appid == appid:
                return True
            stuck = stuck + 1 if landed == seen else 0
            if stuck >= 3:
                return False
            seen = landed
        return False


# ── steps ────────────────────────────────────────────────────────────────────

def expect_big_picture(steam: SteamUI) -> None:
    try:
        steam.connect()
    except SteamUnavailable as unavailable:
        report('Big Picture up', 'FAIL', str(unavailable))
        raise ScenarioAborted('Steam never showed its Big Picture UI') from unavailable
    report('Big Picture up', 'PASS', 'its UI answers')


def _focused_window(windows: WindowSource) -> str:
    windows.catch_up()
    window = next((w for w in windows.last_stack() if w['focused']), None)
    return f'"{window["title"]}" ({window["app_id"]})' if window else 'none'


def _x11_focus() -> str:
    return 'no X11 here' if sys.platform == 'win32' else x11_focus.describe()


def _where_the_focus_is(steam: SteamUI, session: Session) -> str:
    s = session.kd.snapshot()
    return (f'Steam pages: {steam.pages_focus()} | focused window: '
            f'{_focused_window(session.windows)} | {_x11_focus()} | KD: '
            f'visible={s["desktop_visible"]} mapped={s["desktop_mapped"]} '
            f'sunk={s["desktop_sunk"]} header={s["home_header_mapped"]} '
            f'foreground={s["foreground"]!r}')


def _watch_for_a_late_focus(steam: SteamUI, session: Session) -> bool:
    started = time.monotonic()
    if steam.wait_focus_gained(timeouts.LATE_FOCUS):
        report('Steam got the focus late', 'INFO',
               f'{time.monotonic() - started:.1f} s after the deadline — '
               f'{_where_the_focus_is(steam, session)}')
        return True
    report('Steam never got the focus', 'INFO',
           f'not within another {timeouts.LATE_FOCUS:.0f} s — {_where_the_focus_is(steam, session)}')
    return False


def _move_the_mouse_over_steam() -> str:
    from tests.behavioral.harness.virtual_mouse import VirtualMouse
    mouse = VirtualMouse()
    try:
        mouse.place(0.5, 0.5)
        mouse.start_jiggling()
        _pump(_JIGGLE_S)
    finally:
        mouse.close()
    return f'a virtual mouse moved over the middle of the screen for {_JIGGLE_S:.0f} s'


_REMEDIES = () if sys.platform == 'win32' else (
    ('the window manager activates Steam again',
     x11_focus.ask_the_window_manager_to_activate_the_active_window),
    ('the X11 input focus leaves Steam and comes back',
     x11_focus.take_the_input_focus_away),
    ('the mouse moves over Steam', _move_the_mouse_over_steam),
)


def _try_the_remedies(steam: SteamUI, session: Session) -> None:
    for name, remedy in _REMEDIES:
        done = remedy()
        if steam.wait_focus_gained(timeouts.REMEDY):
            report(f'remedy: {name}', 'INFO',
                   f'gave Steam the focus — {done} — {_where_the_focus_is(steam, session)}')
            return
        report(f'remedy: {name}', 'INFO',
               f'no focus within {timeouts.REMEDY:.0f} s — {done}')


def expect_no_menu_of_its_own(steam: SteamUI, after: str) -> None:
    _pump(_STEAM_SHOWS_ITS_MENU_S)
    is_open = steam.main_menu_is_open()
    report(f'Steam\'s own menu stays closed after {after}', 'FAIL' if is_open else 'PASS',
           'it is open' if is_open else 'its page is hidden')


def expect_window_focus(steam: SteamUI, session: Session) -> None:
    if steam.wait_focus_gained(timeouts.CEDE):
        report('Steam has the window focus', 'PASS', 'KD handed it over')
        return
    report('Steam has the window focus', 'FAIL',
           f'no Steam page holds the focus — the pad will not reach it — '
           f'{_where_the_focus_is(steam, session)}')
    _find_what_brings_the_focus_back(steam, session)
    raise ScenarioAborted('Steam never got the window focus')


def _find_what_brings_the_focus_back(steam: SteamUI, session: Session) -> None:
    if not _watch_for_a_late_focus(steam, session):
        _try_the_remedies(steam, session)


def _explain_an_unanswered_pad(steam: SteamUI, session: Session) -> None:
    if steam.has_window_focus():
        if sys.platform != 'win32':
            steam_controllers.explain_a_pad_steam_ignores(session)
        return
    report('Steam lost the window focus it had', 'INFO', _where_the_focus_is(steam, session))
    _find_what_brings_the_focus_back(steam, session)


def focus_game(steam: SteamUI, session: Session, appid: str, name: str) -> None:
    """Walk Big Picture's home page to the game, reading the focus back each press.

    Down and back up first: until a direction is pressed the ring on screen is not
    yet a pad cursor. Then rightwards and, failing that, twice as far leftwards —
    the row opens on whichever game was played last, so the target can lie either
    side of the start, and a failed rightward scan ends at the far end of the row.
    """
    pad = session.pad
    steam.step_past_the_intro(pad.down)
    steam.step(pad.up)
    if (steam.seek_app(appid, pad.right, MAX_HOME_ROW)
            or steam.seek_app(appid, pad.left, 2 * MAX_HOME_ROW)):
        report('the pad reaches Steam', 'PASS', f'focus walked to {steam.focused()}')
        return
    report('the pad reaches Steam', 'FAIL',
           f'focus never reached {name} (app {appid}); it sits on {steam.focused()} — is '
           'the game among the recent games on Big Picture\'s home page?')
    _explain_an_unanswered_pad(steam, session)
    raise ScenarioAborted(f'could not focus app {appid} ({name}) in Steam')


def expect_pad_moves_the_focus(steam: SteamUI, session: Session) -> None:
    pad = session.pad
    start = steam.step_past_the_intro(pad.down)
    for move in (pad.right, pad.right, pad.left, pad.left, pad.left, pad.up):
        landed = steam.step_past_the_intro(move)
        if landed.label and landed != start:
            report('the pad reaches Steam', 'PASS', f'focus moved from {start} to {landed}')
            return
    report('the pad reaches Steam', 'FAIL',
           f'the focus stayed on {steam.focused()} — {steam.where()!r}')
    _explain_an_unanswered_pad(steam, session)
    raise ScenarioAborted('the pad does not move the focus in Big Picture')


def _confirm_until_play_has_the_focus(steam: SteamUI, pad: VirtualPad) -> str | None:
    tile = steam.focused()
    pad.confirm()
    for _ in range(MAX_REPEATED_CONFIRMS):
        focused = steam.wait_focus_in(PLAY_LABELS, timeouts.STEAM_TAKES_A_PRESS)
        if focused is not None:
            return focused
        if steam.focused() != tile:
            break
        report('A pressed again in Steam', 'INFO',
               f'{timeouts.STEAM_TAKES_A_PRESS:.0f} s after the press the focus still sits on {tile}')
        pad.confirm()
    return steam.wait_focus_in(PLAY_LABELS, timeouts.STEAM_PAGE)


def open_game_page(steam: SteamUI, pad: VirtualPad, name: str) -> None:
    focused = _confirm_until_play_has_the_focus(steam, pad)
    if focused is not None:
        report(f'{name} page open in Steam', 'PASS', f'{focused!r} has the focus')
        return
    landed = steam.focus()
    reason = NOT_READY_LABELS.get(landed.strip().casefold())
    if reason is not None:
        report(f'{name} page open in Steam', 'FAIL',
               f'{reason} — Steam shows {landed!r} where Play would be; let it finish '
               'and run again')
        raise ScenarioAborted(f'{name} is not ready to play: {reason}')
    report(f'{name} page open in Steam', 'FAIL',
           f'Play never took the focus; it sits on {landed!r}')
    raise ScenarioAborted('the game page did not open with Play focused')


def press_play(pad: VirtualPad) -> None:
    pad.confirm()
    report('Play pressed in Steam', 'PASS', 'the game starts from Steam, not from a tile')

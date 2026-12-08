from infrastructure.linux.compositor import Compositor
from tests.behavioral.harness import file_browser, pointer
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.file_browser import FileBrowserClient
from tests.behavioral.harness.pointer import PointerWatch, build_pointer_source
from tests.behavioral.harness.screen_holder import check_app_holds_screen
from tests.behavioral.harness.session import ARTIFACTS, Scenario, Session
from tests.behavioral.harness.virtual_mouse import VirtualMouse

FILE_BROWSER_TILE = 'files'
FILE_BROWSER_APP_ID = 'kasual-file-browser'


def _hides_and_comes_back(watch: PointerWatch, mouse: VirtualMouse, where: str) -> None:
    watch.place(mouse)
    pointer.expect_the_watch_sees_the_pointer(watch, mouse, where)
    pointer.expect_hidden_once_idle(watch, where)
    pointer.expect_drawn_while_moving(watch, mouse, f'{where} again')
    pointer.expect_hidden_once_idle(watch, f'{where} again')


def _over_the_file_browser(session: Session, watch: PointerWatch, mouse: VirtualMouse) -> None:
    kd, pad = session.kd, session.pad
    name = kd.tile_name(FILE_BROWSER_TILE)
    shell.launch_tile(kd, pad, FILE_BROWSER_TILE)
    browser = FileBrowserClient()
    session.record('file_browser_snapshots', browser.history)
    session.add_cleanup(lambda: file_browser.shut_down(browser))
    file_browser.expect_browser(browser)
    check_app_holds_screen(session.windows, FILE_BROWSER_APP_ID)
    shell.expect_foreground(kd, name)

    _hides_and_comes_back(watch, mouse, 'over the File Browser')

    shell.open_home_menu(kd, pad)
    shell.close_from_open_menu(kd, pad, about=name)
    file_browser.expect_gone(browser)
    shell.expect_home_view_restored(kd)


def _body(session: Session) -> None:
    watch = PointerWatch(build_pointer_source(), ARTIFACTS)
    session.add_cleanup(watch.discard)
    session.record('pointer', watch.history)
    mouse = VirtualMouse()
    session.add_cleanup(mouse.close)

    _hides_and_comes_back(watch, mouse, 'over KD')
    _over_the_file_browser(session, watch, mouse)


SCENARIO = Scenario(
    name='pointer_hiding',
    title='with a gamepad connected the resting pointer hides over KD and over an app it '
          'launched, and moving the mouse brings it back',
    body=_body,
    not_implemented_on=frozenset({Compositor.COSMIC.value}),
    requires=(
        require.pointer_source(),
        require.still_wallpaper(),
        require.window_source(),
        require.tile(FILE_BROWSER_TILE),
        require.manual('the File Browser the tile launches is current — it is the one '
                       'that has to publish the test API'),
        require.manual('nobody touches the mouse during the run — in a virtual machine, '
                       'keep the host pointer off its window'),
    ),
)

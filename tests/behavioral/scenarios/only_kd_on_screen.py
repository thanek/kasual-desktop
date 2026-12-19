"""Nothing of the desktop environment shows through or over Kasual Desktop."""

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.report import report
from tests.behavioral.harness.screen_capture import (build_screen_capture,
                                                     grim_cannot_capture_cosmic,
                                                     park_the_pointer_if_captured)
from tests.behavioral.harness.screen_probe import ScreenProbe
from tests.behavioral.harness.session import ARTIFACTS, Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    probe = ScreenProbe(kd, build_screen_capture(), ARTIFACTS)
    session.add_cleanup(probe.recede)
    session.record('screen_probe', probe.history)
    parked = park_the_pointer_if_captured()
    if parked:
        report('pointer parked in the bottom-right corner', 'INFO', parked)

    probe.expect_kd_alone('on the Home view')

    shell.open_home_menu(kd, pad)
    probe.expect_kd_alone('with the Home menu open')
    pad.home()
    shell.expect_menu_open(kd, False)
    shell.expect_home_view_restored(kd)


SCENARIO = Scenario(
    name='only_kd_on_screen',
    title='on the Home view, the Home menu open or not, every pixel of the screen is Kasual '
          'Desktop\'s: no panel, dock or popup of the desktop environment over it, no gap '
          'beneath it',
    body=_body,
    unsupported_when=grim_cannot_capture_cosmic,
    requires=(
        require.screen_capture(),
        require.manual('no notification popup is on screen when the run starts'),
    ),
)

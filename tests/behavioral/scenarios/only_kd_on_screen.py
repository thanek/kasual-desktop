"""Nothing of the desktop environment shows through or over Kasual Desktop."""

from infrastructure.linux.compositor import Compositor
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell
from tests.behavioral.harness.screen_capture import build_screen_capture
from tests.behavioral.harness.screen_probe import ScreenProbe
from tests.behavioral.harness.session import ARTIFACTS, Scenario, Session


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    probe = ScreenProbe(kd, build_screen_capture(), ARTIFACTS)
    session.add_cleanup(probe.recede)
    session.record('screen_probe', probe.history)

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
    not_implemented_on=frozenset({Compositor.COSMIC.value}),
    requires=(
        require.screen_capture(),
        require.manual('no notification popup is on screen when the run starts'),
    ),
)

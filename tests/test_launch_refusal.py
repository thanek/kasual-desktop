from domain.catalog.app import App
from domain.lifecycle.launch_refusal import web_kiosk_needs_packaged_firefox


class FakePrompts:
    def web_kiosk_needs_packaged_firefox(self) -> str:
        return "snap firefox"


def _web_kiosk():
    return App(name="Netflix", command="/usr/share/kasual-desktop/apps/web/web.sh",
               args=("https://www.netflix.com",))


def _other():
    return App(name="Files", command="/usr/share/kasual-desktop/apps/files/files.sh")


class TestVodNeedsPackagedFirefox:
    def test_web_kiosk_is_refused_with_a_snap_firefox(self):
        refusal = web_kiosk_needs_packaged_firefox(lambda: True, FakePrompts())
        assert refusal(_web_kiosk()) == "snap firefox"

    def test_web_kiosk_launches_with_a_packaged_firefox(self):
        refusal = web_kiosk_needs_packaged_firefox(lambda: False, FakePrompts())
        assert refusal(_web_kiosk()) is None

    def test_other_apps_do_not_care_about_firefox(self):
        refusal = web_kiosk_needs_packaged_firefox(lambda: True, FakePrompts())
        assert refusal(_other()) is None

    def test_firefox_is_not_probed_for_other_apps(self):
        probed = []
        refusal = web_kiosk_needs_packaged_firefox(lambda: probed.append(1) or True, FakePrompts())
        refusal(_other())
        assert probed == []

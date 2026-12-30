from domain.display.display import SYSTEM_DECIDES
from domain.setup.plan import MachineProfile
from domain.shared.event_emitter import EventEmitter


class FakeDisplays:
    def __init__(self, options=(), chosen=SYSTEM_DECIDES):
        self._options = list(options)
        self._chosen = chosen
        self.choices = []

    def options(self):
        return self._options

    def chosen(self):
        return self._chosen

    def choose(self, display_id):
        self.choices.append(display_id)
        self._chosen = display_id


class FakeRestart:
    def __init__(self):
        self.restarts = 0

    def restart(self):
        self.restarts += 1


class FakeNotifier:
    def __init__(self):
        self.shown = []

    def notify(self, summary, body=""):
        self.shown.append((summary, body))


class FakeGamepadConnection:
    def __init__(self):
        self.connected = EventEmitter()
        self.disconnected = EventEmitter()
        self.on_connected = self.connected.subscribe
        self.on_disconnected = self.disconnected.subscribe


class ManualScheduler:
    def __init__(self):
        self.pending = []

    def call_later(self, delay_ms, callback):
        self.pending.append((delay_ms, callback))

    def run_pending(self):
        for _delay, callback in self.pending:
            callback()
        self.pending = []


class ManualClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class BareFedora:
    def machine(self):
        return MachineProfile(arch="x86_64", distro_id="fedora")

    def has_command(self, name):
        return False

    def path_exists(self, pattern):
        return False

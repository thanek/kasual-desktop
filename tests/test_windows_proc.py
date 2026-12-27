"""Tests for infrastructure.windows.proc — psutil-backed parent-PID lookup.

A fake ``psutil`` is injected so the tests run with or without the real
package installed.
"""

import sys
import types

from infrastructure.windows.proc import parent_pid, steam_is_running


class _NoSuchProcess(Exception):
    pass


def _fake_psutil(monkeypatch, *, ppid=None, raises=False):
    """Install a fake ``psutil`` module whose Process(pid) yields ppid()."""
    class _Process:
        def __init__(self, pid):
            if raises:
                raise _NoSuchProcess(pid)
        def ppid(self):
            return ppid

    mod = types.ModuleType("psutil")
    mod.Process = _Process
    mod.NoSuchProcess = _NoSuchProcess
    monkeypatch.setitem(sys.modules, "psutil", mod)


class TestParentPid:
    def test_returns_ppid(self, monkeypatch):
        _fake_psutil(monkeypatch, ppid=42)
        assert parent_pid(1234) == 42

    def test_none_when_process_gone(self, monkeypatch):
        _fake_psutil(monkeypatch, raises=True)
        assert parent_pid(1234) is None


class TestSteamIsRunning:
    def _with_processes(self, monkeypatch, *names):
        _fake_psutil(monkeypatch)
        sys.modules["psutil"].process_iter = lambda _attrs: [
            types.SimpleNamespace(info={"name": name}) for name in names]

    def test_true_when_the_client_is_among_the_processes(self, monkeypatch):
        self._with_processes(monkeypatch, None, "explorer.exe", "Steam.exe")
        assert steam_is_running()

    def test_a_leftover_helper_is_not_the_client(self, monkeypatch):
        self._with_processes(monkeypatch, "steamwebhelper.exe", "steamservice.exe")
        assert not steam_is_running()

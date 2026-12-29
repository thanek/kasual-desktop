"""Looks once a day for a newer release of Kasual Desktop and tells about each one once."""

from collections.abc import Callable
from enum import Enum, auto
from typing import Any, Protocol

from domain.shared.event_emitter import EventEmitter, Unsubscribe
from domain.shared.scheduler import Scheduler
from domain.shared.switch import Switch
from domain.updates.release_number import is_newer, release_number

FIRST_LOOK_AFTER_MS = 30_000
LOOKS_AGAIN_EVERY_MS = 60 * 60 * 1000
CHECK_STAYS_FRESH_S = 24 * 60 * 60


class ReleaseFeed(Protocol):
    def latest_version(self) -> str | None: ...


class UpdateMemory(Switch, Protocol):
    def checked_at(self) -> float | None: ...
    def latest(self) -> str | None: ...
    def remember_check(self, at: float, latest: str) -> None: ...
    def announced(self) -> str | None: ...
    def set_announced(self, version: str) -> None: ...


class Lookup(Protocol):
    @property
    def is_running(self) -> bool: ...
    def start(self, look_up: Callable[[], Any], then: Callable[[Any | None], None]) -> None: ...


class UpdateStatus(Enum):
    NOT_CHECKED = auto()
    CHECKING = auto()
    FAILED = auto()
    LATEST = auto()
    AVAILABLE = auto()


class UpdateWatch(Switch):
    def __init__(self, installed: str, feed: ReleaseFeed, memory: UpdateMemory, lookup: Lookup,
                 scheduler: Scheduler, clock: Callable[[], float], looks_by_itself: bool = True) -> None:
        self.installed = installed
        self._feed = feed
        self._memory = memory
        self._lookup = lookup
        self._scheduler = scheduler
        self._clock = clock
        self._looks_by_itself = looks_by_itself
        self._running = False
        self._user_asked = False
        self._failed = False
        self._changed: EventEmitter[UpdateStatus] = EventEmitter()
        self._new_version: EventEmitter[str] = EventEmitter()

    @property
    def available(self) -> str | None:
        latest = self._memory.latest()
        return latest if latest is not None and is_newer(latest, than=self.installed) else None

    @property
    def status(self) -> UpdateStatus:
        if self._lookup.is_running:
            return UpdateStatus.CHECKING
        if self._failed:
            return UpdateStatus.FAILED
        if self.available is not None:
            return UpdateStatus.AVAILABLE
        return UpdateStatus.LATEST if self._is_check_fresh() else UpdateStatus.NOT_CHECKED

    def on_changed(self, handler: Callable[[UpdateStatus], None]) -> Unsubscribe:
        return self._changed.subscribe(handler)

    def on_new_version(self, handler: Callable[[str], None]) -> Unsubscribe:
        return self._new_version.subscribe(handler)

    def is_enabled(self) -> bool:
        return self._memory.is_enabled()

    def set_enabled(self, enabled: bool) -> None:
        self._memory.set_enabled(enabled)
        if self._running:
            self._look_if_due()

    def start(self) -> None:
        if self._looks_by_itself and not self._running:
            self._running = True
            self._scheduler.call_later(FIRST_LOOK_AFTER_MS, self._tick)

    def stop(self) -> None:
        self._running = False

    def check_now(self) -> None:
        self._user_asked = True
        self._look()

    def _tick(self) -> None:
        if not self._running:
            return
        self._look_if_due()
        self._scheduler.call_later(LOOKS_AGAIN_EVERY_MS, self._tick)

    def _look_if_due(self) -> None:
        if self.is_enabled() and not self._is_check_fresh():
            self._look()

    def _is_check_fresh(self) -> bool:
        checked_at = self._memory.checked_at()
        return checked_at is not None and 0 <= self._clock() - checked_at < CHECK_STAYS_FRESH_S

    def _look(self) -> None:
        if self._lookup.is_running:
            return
        self._lookup.start(self._feed.latest_version, then=self._take)
        self._changed.emit(self.status)

    def _take(self, latest: str | None) -> None:
        user_asked, self._user_asked = self._user_asked, False
        answered = latest is not None and release_number(latest) is not None
        self._failed = user_asked and not answered
        if answered:
            self._memory.remember_check(self._clock(), latest)
        self._changed.emit(self.status)
        self._announce(user_already_sees_it=user_asked)

    def _announce(self, user_already_sees_it: bool) -> None:
        version = self.available
        if version is None or version == self._memory.announced():
            return
        self._memory.set_announced(version)
        if not user_already_sees_it:
            self._new_version.emit(version)

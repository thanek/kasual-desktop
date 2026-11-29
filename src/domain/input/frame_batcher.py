"""Sends button changes at once and analog motion at a bounded rate, never dropping the last value."""

from __future__ import annotations

from kasual_kit.pad_frame import PadFrame

ANALOG_INTERVAL_S = 1 / 60


class FrameBatcher:
    def __init__(self, interval_s: float = ANALOG_INTERVAL_S) -> None:
        self._interval_s = interval_s
        self._pending = PadFrame()
        self._last_sent_at: float | None = None

    def add(self, frame: PadFrame, now: float) -> PadFrame | None:
        self._pending.absorb(frame)
        if frame.has_buttons or self.due_in(now) == 0:
            return self.take(now)
        return None

    def due_in(self, now: float) -> float | None:
        if not self._pending:
            return None
        if self._last_sent_at is None:
            return 0
        return max(0.0, self._last_sent_at + self._interval_s - now)

    def take(self, now: float) -> PadFrame | None:
        frame, self._pending = self._pending, PadFrame()
        if not frame:
            return None
        self._last_sent_at = now
        return frame

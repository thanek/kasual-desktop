"""How round the corners of Kasual Desktop and its apps are, as it tells the apps it launches."""

import json
import os
from dataclasses import dataclass

CORNERS_ENV = "KD_CORNERS"
CAPSULE = None
_LIST_INSET = 24
_ROW_RADIUS_FLOOR = 12


@dataclass(frozen=True, kw_only=True)
class Corners:
    card_radius: int
    control_radius: int | None = CAPSULE
    roundness: float = 1.0

    @property
    def row_radius(self) -> int:
        floor = (_ROW_RADIUS_FLOOR if self.control_radius is CAPSULE
                 else min(_ROW_RADIUS_FLOOR, self.control_radius))
        return max(self.rounded(floor), concentric(self.card_radius, _LIST_INSET))

    def control(self, height: int) -> int:
        capsule = height // 2
        if self.control_radius is CAPSULE:
            return self.rounded(capsule)
        return min(self.rounded(self.control_radius), capsule)

    def card(self, height: int) -> int:
        return min(self.card_radius, height // 2)

    def menu(self, row_height: int, inset: int) -> int:
        return min(self.card_radius, row_height // 2 + inset)

    def rounded(self, radius: float) -> int:
        return round(radius * self.roundness)

    def for_apps(self) -> str:
        return json.dumps({"card_radius": self.card_radius, "control_radius": self.control_radius,
                           "roundness": self.roundness})


def concentric(container_radius: int, inset: int) -> int:
    return max(0, container_radius - inset)


_WITHOUT_KASUAL_DESKTOP = Corners(card_radius=40)


def kasual_desktop_corners() -> Corners:
    try:
        told = json.loads(os.environ[CORNERS_ENV])
        control = told["control_radius"]
        return Corners(card_radius=int(told["card_radius"]),
                       control_radius=CAPSULE if control is None else int(control),
                       roundness=float(told["roundness"]))
    except (KeyError, ValueError, TypeError):
        return _WITHOUT_KASUAL_DESKTOP

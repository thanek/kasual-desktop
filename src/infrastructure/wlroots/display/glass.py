"""Frosted panes on Hyprland and SwayFX: a layer rule blurs Kasual Desktop's glass surfaces whole."""

import logging
import subprocess
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.glass import Backdrop, Pane
from infrastructure.linux.wayland.layer_shell import set_scope

logger = logging.getLogger(__name__)

GLASS_SCOPE = "kasual-glass"
# Above the dim of an overlay's backdrop, below the panes drawn over it.
_IGNORE_ALPHA = 0.11
_CLI_TIMEOUT_S = 2.0
_ACCEPTED = "ok"


def _call(*command: str) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=_CLI_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("%s failed: %s", command[0], exc)
        return None


def _run(*command: str) -> str:
    done = _call(*command)
    return done.stdout.strip() if done is not None else ""


class LayerRuleBackdrop(Backdrop):
    refracts = False

    def prepare(self, window: QWidget) -> None:
        set_scope(window, GLASS_SCOPE)

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        pass


def blur_on_hyprland() -> None:
    lua = (f'hl.layer_rule({{ match = {{ namespace = "^{GLASS_SCOPE}$" }}, '
           f'blur = true, ignore_alpha = {_IGNORE_ALPHA} }})')
    if _run("hyprctl", "eval", lua) == _ACCEPTED:
        return
    rule = f"blur on, ignore_alpha {_IGNORE_ALPHA}, match:namespace ^{GLASS_SCOPE}$"
    if _run("hyprctl", "keyword", "layerrule", rule) == _ACCEPTED:
        return
    for legacy in (f"blur, {GLASS_SCOPE}", f"ignorealpha {_IGNORE_ALPHA}, {GLASS_SCOPE}"):
        logger.info("Hyprland layerrule %s: %s", legacy,
                    _run("hyprctl", "keyword", "layerrule", legacy))


def blur_on_swayfx() -> bool:
    done = _call("swaymsg", "layer_effects", GLASS_SCOPE,
                 "blur enable; blur_ignore_transparent enable")
    blurs = done is not None and done.returncode == 0
    logger.info("Sway layer_effects %s", "accepted" if blurs else "refused: no blur behind glass")
    return blurs

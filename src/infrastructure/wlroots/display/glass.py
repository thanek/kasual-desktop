"""Frosted panes on Hyprland and SwayFX: a layer rule blurs Kasual Desktop's glass surfaces whole."""

import logging

from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.glass import Backdrop, Pane
from infrastructure.linux import cli
from infrastructure.linux.wayland.layer_shell import set_scope
from infrastructure.wlroots import hyprctl

logger = logging.getLogger(__name__)

GLASS_SCOPE = "kasual-glass"
# Above the dim of an overlay's backdrop, below the panes drawn over it.
_IGNORE_ALPHA = 0.11


class LayerRuleBackdrop(Backdrop):
    refracts = False

    def prepare(self, window: QWidget) -> None:
        set_scope(window, GLASS_SCOPE)

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        pass


def blur_on_hyprland() -> None:
    lua = (f'hl.layer_rule({{ match = {{ namespace = "^{GLASS_SCOPE}$" }}, '
           f'blur = true, ignore_alpha = {_IGNORE_ALPHA} }})')
    rule = f"blur on, ignore_alpha {_IGNORE_ALPHA}, match:namespace ^{GLASS_SCOPE}$"
    if hyprctl.configure(lua, "layerrule", rule):
        return
    for legacy in (f"blur, {GLASS_SCOPE}", f"ignorealpha {_IGNORE_ALPHA}, {GLASS_SCOPE}"):
        logger.info("Hyprland layerrule %s: %s", legacy,
                    hyprctl.set_keyword("layerrule", legacy))


def blur_on_swayfx() -> bool:
    done = cli.run(["swaymsg", "layer_effects", GLASS_SCOPE,
                    "blur enable; blur_ignore_transparent enable"])
    blurs = done is not None and done.returncode == 0
    logger.info("Sway layer_effects %s", "accepted" if blurs else "refused: no blur behind glass")
    return blurs

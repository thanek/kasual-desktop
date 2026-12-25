"""How each kind of system installs LayerShellQt; the first match wins.

A recipe's strings are translated as it is built, so after the composition root installs the translator.
"""

from domain.setup.plan import GOAL_REACHED, Recipe, Step
from domain.shared.i18n import translate

PACKAGE = "layer-shell-qt"

_ANY_OTHER_DISTRO: tuple[str, ...] = ()

_INSTALL_COMMANDS = (
    (("debian", "ubuntu"), f"sudo apt install {PACKAGE}"),
    (("fedora", "rhel", "centos"), f"sudo dnf install {PACKAGE}"),
    (("arch", "manjaro", "endeavouros"), f"sudo pacman -S {PACKAGE}"),
    (_ANY_OTHER_DISTRO, ""),
)


def all_recipes() -> tuple[Recipe, ...]:
    return tuple(
        Recipe(
            key=f"install-layer-shell-qt-{'-'.join(distros) or 'other'}",
            distros=distros,
            notice="",
            steps=(_install_step(command), _restart_step()),
        )
        for distros, command in _INSTALL_COMMANDS
    )


def _install_step(command: str) -> Step:
    return Step(
        title=translate("Kasual Desktop", "Install LayerShellQt for Qt 6"),
        instruction=translate(
            "Kasual Desktop",
            "The package is called layer-shell-qt and works only with your "
            "distribution's own PyQt6. PyQt6 installed with pip cannot use it.",
        ),
        check=GOAL_REACHED,
        command=command,
    )


def _restart_step() -> Step:
    return Step(
        title=translate("Kasual Desktop", "Restart Kasual Desktop"),
        instruction=translate(
            "Kasual Desktop",
            "Qt chooses its shell integration once, when the application starts, "
            "so this session keeps running without it however the installation "
            "goes.",
        ),
        check=GOAL_REACHED,
    )

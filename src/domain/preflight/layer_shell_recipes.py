"""The ways to a working LayerShellQt, one recipe per kind of system; the first match wins.

A recipe's strings are translated as it is built, so after the composition root installs the translator.
"""

from domain.preflight.layer_shell import NO_LIBRARY, NO_PLUGIN
from domain.setup.plan import GOAL_REACHED, Recipe, Step
from domain.shared.i18n import translate

UPSTREAM = "https://invent.kde.org/plasma/layer-shell-qt"

PACKAGE = "layer-shell-qt"

_DEBIAN_FAMILY = ("debian", "ubuntu", "pop", "raspbian", "linuxmint")

_INSTALL_COMMANDS = (
    (("fedora", "rhel", "centos"), f"sudo dnf install {PACKAGE}"),
    (("arch", "manjaro", "endeavouros"), f"sudo pacman -S {PACKAGE}"),
    ((), ""),   # anything else: named, not commanded
)


def all_recipes() -> tuple[Recipe, ...]:
    return (_debian_family(), *_install_recipes())


def _debian_family() -> Recipe:
    return Recipe(
        key="debian-layer-shell-qt",
        traits=(NO_PLUGIN,),
        distros=_DEBIAN_FAMILY,
        notice=_notice(),
        steps=(
            Step(
                title=translate(
                    "Kasual Desktop", "Install LayerShellQt for Qt 6"),
                instruction=translate(
                    "Kasual Desktop",
                    "From Ubuntu 25.04 and Debian 13 on, the layer-shell-qt package "
                    "is the Qt 6 build, and installing it is all it takes.",
                ),
                check=GOAL_REACHED,
                command=f"sudo apt install {PACKAGE}",
            ),
            Step(
                title=translate(
                    "Kasual Desktop", "Or build it against Qt 6"),
                instruction=translate(
                    "Kasual Desktop",
                    "Releases still on Plasma 5 — Ubuntu 24.04, Debian 12 and the "
                    "distributions built on them, such as Pop!_OS 24.04 and Linux "
                    "Mint 22 — package layer-shell-qt for Qt 5 only, and the plugin "
                    "has to match the Qt that PyQt6 runs on. Build the 5.27 series "
                    "with -DQT_MAJOR_VERSION=6 for Qt 6.4; the 6.x series needs Qt "
                    "6.6 or newer. The soname is no guide — it tracks LayerShellQt's "
                    "own version, not Qt's.",
                ),
                check=GOAL_REACHED,
                command=f"git clone {UPSTREAM}",
            ),
            _restart_step(),
        ),
    )


def _install_recipes() -> tuple[Recipe, ...]:
    return tuple(
        Recipe(
            key=f"install-{trait}-{'-'.join(distros) or 'other'}",
            traits=(trait,),
            distros=distros,
            notice=_notice(),
            steps=(
                Step(
                    title=translate(
                        "Kasual Desktop", "Install LayerShellQt for Qt 6"),
                    instruction=instruction,
                    check=GOAL_REACHED,
                    command=command,
                ),
                _restart_step(),
            ),
        )
        for trait, instruction in (
            (NO_PLUGIN, _missing_plugin_instruction()),
            (NO_LIBRARY, _missing_library_instruction()),
        )
        for distros, command in _INSTALL_COMMANDS
    )


def _missing_plugin_instruction() -> str:
    return translate(
        "Kasual Desktop",
        "The package is called layer-shell-qt. It must be the Qt 6 build: the "
        "shell-integration plugin is version-locked to the Qt that PyQt6 runs on, "
        "and a Qt 5 one is invisible to this process.",
    )


def _missing_library_instruction() -> str:
    return translate(
        "Kasual Desktop",
        "Qt's side of the integration is already installed; what is missing is "
        "libLayerShellQtInterface, which ships in the same layer-shell-qt package.",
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


def _notice() -> str:
    return translate(
        "Kasual Desktop",
        "This affects every layer-shell compositor Kasual Desktop supports — "
        "KWin, Sway, Hyprland, cosmic-comp, labwc and wayfire — not just this "
        "one. GNOME is the exception: there the bundled Shell extension does the "
        "same job.",
    )

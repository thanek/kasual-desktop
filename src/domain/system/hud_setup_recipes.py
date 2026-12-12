"""The ways to a HUD over every game, safest first: MangoHud runs inside each process it attaches to, and a fault in it takes that process down.

A recipe's strings are translated as it is built, so after the composition root installs the translator.
"""

from domain.setup.plan import COMMAND, GOAL_REACHED, PATH, Check, Recipe, Step
from domain.shared.i18n import translate
from domain.system.hud_setup import NO_HUD_CONFIG, NO_SESSION_HUD

MANGOHUD_CONFIG = "~/.config/MangoHud/MangoHud.conf"
CONFIG_FILE = "~/.config/environment.d/50-kasual-mangohud.conf"
RELOAD_SESSION = "systemctl --user daemon-reload"

_CREATE_MANGOHUD_CONFIG = f"mkdir -p ~/.config/MangoHud && touch {MANGOHUD_CONFIG}"
_WRITE_AND_RELOAD = ("mkdir -p ~/.config/environment.d && "
                     f"echo MANGOHUD=1 > {CONFIG_FILE} && {RELOAD_SESSION}")


def all_recipes() -> tuple[Recipe, ...]:
    return (
        Recipe(
            key="mangohud-configured",
            traits=(NO_HUD_CONFIG,),
            notice=_configured_notice(),
            steps=(_install_step(), _config_step()),
        ),
        Recipe(
            key="mangohud-reaches-games",
            traits=(NO_SESSION_HUD,),
            notice=_reaching_notice(),
            steps=(_launcher_step(), _session_step()),
        ),
    )


def _install_step() -> Step:
    return Step(
        title=translate("Kasual Desktop", "Install MangoHud"),
        instruction=translate(
            "Kasual Desktop",
            "MangoHud is in the software centre and the package manager of most "
            "distributions, under the name mangohud.",
        ),
        check=Check(COMMAND, "mangohud"),
    )


def _config_step() -> Step:
    return Step(
        title=translate("Kasual Desktop", "Create its configuration file"),
        instruction=translate(
            "Kasual Desktop",
            "An empty file is enough: MangoHud fills in its defaults, and Kasual "
            "Desktop writes the level you pick in the Home Menu into it.",
        ),
        check=Check(PATH, MANGOHUD_CONFIG),
        command=_CREATE_MANGOHUD_CONFIG,
    )


def _launcher_step() -> Step:
    return Step(
        title=translate(
            "Kasual Desktop", "Let Kasual Desktop start your launcher"),
        instruction=translate(
            "Kasual Desktop",
            "Close Steam (or Heroic, or Lutris) and start it from its tile, or pick "
            "a game tile with the launcher closed. A launcher Kasual Desktop starts "
            "is given the HUD, and hands it to every game it goes on to start — "
            "while one that was already running starts them from its own "
            "environment, without it. Nothing to install, nothing to undo.",
        ),
        check=GOAL_REACHED,
    )


def _session_step() -> Step:
    return Step(
        title=translate(
            "Kasual Desktop", "Or hand the whole session to MangoHud"),
        instruction=translate(
            "Kasual Desktop",
            "Files in ~/.config/environment.d hold what a desktop session starts "
            "everything else with, so this reaches every game whoever starts it — "
            "and every other Vulkan application too, which is the cost. MangoHud "
            "runs inside each process it attaches to, and a fault in it takes that "
            "application down. The command loads the file into the session as well; "
            "a launcher already running keeps the environment it started with and "
            "hands that one to its games, so restart it. To undo all this, delete "
            "the file and reload the session the same way.",
        ),
        check=GOAL_REACHED,
        command=_WRITE_AND_RELOAD,
    )


def _configured_notice() -> str:
    return translate(
        "Kasual Desktop",
        "Games Kasual Desktop starts get the HUD as soon as the file exists; "
        "check again here to see whether the rest of them do too.",
    )


def _reaching_notice() -> str:
    return translate(
        "Kasual Desktop",
        "Either way this leaves the HUD loaded, not shown: whether it is on screen "
        "stays MangoHud's own setting, and the Home Menu's toggle over a game.",
    )

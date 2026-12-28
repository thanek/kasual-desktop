"""The commands `kasual-desktop <command>` gives to the Kasual Desktop that is already running."""

SHOW = "show"
REMOTE_COMMANDS = {
    SHOW: "Show",
    "hide": "Hide",
    "show-menu": "ShowMenu",
    "hide-menu": "HideMenu",
    "toggle-menu": "ToggleMenu",
    "quit": "Quit",
}


def is_remote_command(arguments: list[str]) -> bool:
    return len(arguments) == 1 and arguments[0] in REMOTE_COMMANDS

"""Which Wayland compositor this session runs."""

import enum
import os
import stat


class Compositor(enum.Enum):
    KDE = "kde"
    GNOME = "gnome"
    SWAY = "sway"
    HYPRLAND = "hyprland"
    COSMIC = "cosmic"
    CINNAMON = "cinnamon"
    LABWC = "labwc"
    WAYFIRE = "wayfire"
    UNKNOWN = "unknown"


def _is_socket(path: str) -> bool:
    try:
        return stat.S_ISSOCK(os.stat(path).st_mode)
    except OSError:
        return False


def _in_sway_session() -> bool:
    socket_path = os.environ.get("SWAYSOCK", "")
    return bool(socket_path) and _is_socket(socket_path)


def _in_hyprland_session() -> bool:
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    if not signature:
        return False
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "")
    return any(
        _is_socket(os.path.join(base, "hypr", signature, ".socket.sock"))
        for base in (runtime_dir, "/tmp")   # /tmp: Hyprland before 0.40
        if base
    )


def _session_names() -> str:
    """The session's own names, lowercased. Raspberry Pi OS reports its compositor
    only inside a composite name (``LXDE-pi-labwc``), so these are matched loosely."""
    return ":".join((
        os.environ.get("XDG_CURRENT_DESKTOP", ""),
        os.environ.get("XDG_SESSION_DESKTOP", ""),
    )).lower()


def detect_compositor() -> Compositor:
    """Identify the running Wayland compositor from session env vars.

    A wlroots instance handle (Sway's SWAYSOCK, Hyprland's signature) is decided
    first: it is exported only inside that compositor's own session, whereas a
    nested Sway or Hyprland run under a KDE session inherits KDE_FULL_SESSION from
    its parent and would otherwise be taken for KDE.

    The handle only counts while its socket is alive. Sway's packaging imports
    SWAYSOCK into the systemd user manager, which outlives the session and hands
    the stale value to every session that follows.
    """
    if _in_sway_session():
        return Compositor.SWAY
    if _in_hyprland_session():
        return Compositor.HYPRLAND
    desktop = _session_names()
    if os.environ.get("KDE_FULL_SESSION") or "kde" in desktop:
        return Compositor.KDE
    if "gnome" in desktop:
        return Compositor.GNOME
    if "cosmic" in desktop:
        return Compositor.COSMIC
    if "cinnamon" in desktop:
        return Compositor.CINNAMON
    if "labwc" in desktop:
        return Compositor.LABWC
    if "wayfire" in desktop:
        return Compositor.WAYFIRE
    return Compositor.UNKNOWN

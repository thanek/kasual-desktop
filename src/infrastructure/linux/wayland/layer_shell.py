import ctypes
import logging
import os

from PyQt6 import sip
from PyQt6.QtCore import QLibraryInfo, QObject, QT_VERSION_STR
from PyQt6.QtGui import QGuiApplication, QWindow
from PyQt6.QtWidgets import QWidget

# Enums are platform-neutral vocabulary defined in common; this is the Wayland
# binding that consumes them.
from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer

logger = logging.getLogger(__name__)

# The soname follows LayerShellQt's own version, not Qt's: the 5.27 series installs
# .so.5 even when built against Qt 6, while Plasma 6's LayerShellQt is .so.6.
_LIB_NAMES = (
    "libLayerShellQtInterface.so.6",
    "libLayerShellQtInterface.so.5",
)

_KEYBOARD_ASKED_FOR = "kasual_keyboard_asked_for"

_PLUGIN = os.path.join("wayland-shell-integration", "liblayer-shell.so")

# Mangled C++ symbols (from `nm -D libLayerShellQtInterface.so.*`).
_SYM_GET     = "_ZN12LayerShellQt6Window3getEP7QWindow"
_SYM_LAYER   = "_ZN12LayerShellQt6Window8setLayerENS0_5LayerE"
_SYM_ANCHORS = "_ZN12LayerShellQt6Window10setAnchorsE6QFlagsINS0_6AnchorEE"
_SYM_EXCL    = "_ZN12LayerShellQt6Window16setExclusiveZoneEi"
_SYM_KBD     = "_ZN12LayerShellQt6Window24setKeyboardInteractivityENS0_21KeyboardInteractivityE"
_SYM_SIZE    = "_ZN12LayerShellQt6Window14setDesiredSizeERK5QSize"


class _QSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int)]


_lib = None  # CDLL once bound, False once known-unavailable, None untried


def integration_plugin() -> "str | None":
    """The shell-integration plugin ``QT_WAYLAND_SHELL_INTEGRATION=layer-shell``
    loads, if this Qt has one.

    Looked for before the interface library, and not merely for tidiness: the
    library's soname says nothing about which Qt it was built for, so binding it
    first could pull a Qt5 build into this Qt6 process. The plugin lives inside
    *this* Qt's own plugin directory, which settles the question — and its absence
    is precisely what leaves every window unmapped when the integration is named
    anyway.
    """
    roots = [p for p in os.environ.get("QT_PLUGIN_PATH", "").split(os.pathsep) if p]
    roots.append(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
    return next((path for path in (os.path.join(r, _PLUGIN) for r in roots)
                 if os.path.isfile(path)), None)


def _bind(lib):
    """Attach LayerShellQt::Window's exported entry points to *lib*."""
    lib._ls_get = getattr(lib, _SYM_GET)
    lib._ls_get.restype = ctypes.c_void_p
    lib._ls_get.argtypes = [ctypes.c_void_p]
    for attr, sym in (("_ls_layer", _SYM_LAYER), ("_ls_anchors", _SYM_ANCHORS),
                      ("_ls_excl", _SYM_EXCL), ("_ls_kbd", _SYM_KBD)):
        fn = getattr(lib, sym)
        fn.restype = None
        # QFlags<Anchor> and the enums are all int-sized across the ABI.
        fn.argtypes = [ctypes.c_void_p, ctypes.c_int]
        setattr(lib, attr, fn)
    lib._ls_size = _bind_the_size_setter(lib)
    return lib


def _bind_the_size_setter(lib):
    """LayerShellQt 6.3.4, the one in Debian 13, has none; only a compositor
    whose surfaces stay mapped needs it."""
    setter = getattr(lib, _SYM_SIZE, None)
    if setter is not None:
        setter.restype = None
        setter.argtypes = [ctypes.c_void_p, ctypes.POINTER(_QSize)]
    return setter


def _load():
    global _lib
    if _lib is not None:
        return _lib or None
    _lib = False
    if integration_plugin() is None:
        # Naming the version and the directory searched is what distinguishes "not
        # installed" from "installed, but this is a different Qt" — a pip PyQt6 in
        # an activated virtualenv answers here with its own bundled plugin dir.
        logger.warning(
            "Qt %s ships no wlr-layer-shell integration plugin under %s — "
            "layer-shell surfaces unavailable", QT_VERSION_STR,
            QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
        return None
    for name in _LIB_NAMES:
        try:
            _lib = _bind(ctypes.CDLL(name))
            return _lib
        except OSError:
            continue
        except AttributeError as exc:
            logger.warning("%s exports no LayerShellQt::Window (%s)", name, exc)
            return None
    logger.warning("The layer-shell plugin is installed but none of %s is — "
                   "layer-shell surfaces unavailable", " / ".join(_LIB_NAMES))
    return None


def is_available(*, with_sizing: bool = False) -> bool:
    """True if LayerShellQt could be bound (system Qt with the lib present)."""
    lib = _load()
    return lib is not None and (not with_sizing or lib._ls_size is not None)


def _ls_handle(widget: QWidget) -> "tuple[ctypes.CDLL, int] | None":
    """The (lib, LayerShellQt::Window*) pair for `widget`, or None off Wayland /
    without the lib / before the native QWindow exists."""
    if QGuiApplication.platformName() != "wayland":
        return None
    lib = _load()
    if lib is None:
        return None
    widget.winId()  # create the native QWindow (shell surface comes at show())
    qwin = widget.windowHandle()
    if qwin is None:
        logger.error("DBG layer_shell: windowHandle() is None after winId()")
        return None
    ls_window = lib._ls_get(sip.unwrapinstance(qwin))
    if not ls_window:
        logger.error("DBG layer_shell: LayerShellQt::Window::get() returned null")
        return None
    return lib, ls_window


def make_layer_surface(
    widget: QWidget,
    *,
    layer: Layer = Layer.TOP,
    anchors: Anchor = Anchor.NONE,
    exclusive_zone: int = 0,
    keyboard: Keyboard = Keyboard.NONE,
) -> bool:
    """Configure `widget`'s top-level window as a layer-shell surface.

    Must be called before widget.show(). Returns True on success, False if
    not on Wayland, LayerShellQt is unavailable, or the handle creation failed.
    """
    got = _ls_handle(widget)
    if got is None:
        return False
    lib, ls_window = got
    lib._ls_layer(ls_window, int(layer))
    lib._ls_anchors(ls_window, int(anchors))
    lib._ls_excl(ls_window, exclusive_zone)
    _ask_for_keyboard(widget, lib, ls_window, keyboard)
    return True


def _ask_for_keyboard(widget: QWidget, lib, ls_window: int, keyboard: Keyboard) -> None:
    lib._ls_kbd(ls_window, int(keyboard))
    widget.windowHandle().setProperty(_KEYBOARD_ASKED_FOR, int(keyboard))


def has_given_up_the_keyboard(window: QWindow) -> bool:
    return window.property(_KEYBOARD_ASKED_FOR) == Keyboard.NONE


def set_keyboard(widget: QWidget, keyboard: Keyboard) -> bool:
    """Change keyboard interactivity of an already-promoted surface."""
    got = _ls_handle(widget)
    if got is None:
        return False
    lib, ls_window = got
    _ask_for_keyboard(widget, lib, ls_window, keyboard)
    return True


def set_layer(widget: QWidget, layer: Layer) -> bool:
    """Move an already-promoted surface to a different compositor layer."""
    got = _ls_handle(widget)
    if got is None:
        return False
    lib, ls_window = got
    lib._ls_layer(ls_window, int(layer))
    return True


def set_anchors(widget: QWidget, anchors: Anchor) -> bool:
    """Re-anchor an already-promoted surface."""
    got = _ls_handle(widget)
    if got is None:
        return False
    lib, ls_window = got
    lib._ls_anchors(ls_window, int(anchors))
    return True


def set_size(widget: QWidget, width: int, height: int) -> bool:
    """Ask for a surface size; an axis of 0 defers to the window's own."""
    got = _ls_handle(widget)
    if got is None:
        return False
    lib, ls_window = got
    if lib._ls_size is None:
        return False
    lib._ls_size(ls_window, ctypes.byref(_QSize(width, height)))
    return True


def set_scope(widget: QWidget, scope: str) -> bool:
    """Name the surface's namespace, by which compositors match their layer rules;
    it is sent as the surface is created, so call it before the first show."""
    got = _ls_handle(widget)
    if got is None:
        return False
    _, ls_window = got
    return sip.wrapinstance(ls_window, QObject).setProperty("scope", scope)

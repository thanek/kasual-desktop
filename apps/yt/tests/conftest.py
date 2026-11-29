import sys
import types
from unittest.mock import MagicMock

# Stub out Qt WebEngine before any import — it is not available in a headless
# test environment, nor needed for pure logic tests.
for mod in (
    'PyQt6.QtWebEngineWidgets',
    'PyQt6.QtWebEngineCore',
):
    if mod not in sys.modules:
        sys.modules[mod] = MagicMock()

# Replace QWebEngineUrlRequestInterceptor with a real base class so AdBlocker
# can be subclassed and instantiated without a running Qt application.
import types as _types
_wec = sys.modules['PyQt6.QtWebEngineCore']
_wec.QWebEngineUrlRequestInterceptor = type('QWebEngineUrlRequestInterceptor', (), {})

import os, sys as _sys
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'lib'))

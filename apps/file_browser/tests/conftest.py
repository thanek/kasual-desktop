import os
import sys
import tempfile

# Forced, not defaulted: a COSMIC session exports QT_QPA_PLATFORM itself, and
# honouring it would flash a real window per widget test (see tests/conftest.py).
os.environ["QT_QPA_PLATFORM"] = os.environ.get("KD_TEST_PLATFORM", "offscreen")

_home = tempfile.TemporaryDirectory(prefix="file-browser-tests-")
os.environ["HOME"] = _home.name
os.environ["XDG_CACHE_HOME"] = os.path.join(_home.name, ".cache")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib"))

import pytest


@pytest.fixture(scope="session", autouse=True)
def bundled_fontawesome5(qapp):
    import fa_icons
    fa_icons.install_bundled_fontawesome5()

import os
import sys

# Forced, not defaulted: a COSMIC session exports QT_QPA_PLATFORM itself, and
# honouring it would flash a real window per widget test (see tests/conftest.py).
os.environ["QT_QPA_PLATFORM"] = os.environ.get("KD_TEST_PLATFORM", "offscreen")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib"))

import pytest


@pytest.fixture(scope="session", autouse=True)
def bundled_fontawesome5(qapp):
    import fa_icons
    fa_icons.install_bundled_fontawesome5()

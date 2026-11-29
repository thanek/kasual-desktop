import os
import sys

# Forced, not defaulted: a COSMIC session exports QT_QPA_PLATFORM itself, and
# honouring it would flash a real window per widget test (see tests/conftest.py).
os.environ["QT_QPA_PLATFORM"] = os.environ.get("KD_TEST_PLATFORM", "offscreen")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib"))

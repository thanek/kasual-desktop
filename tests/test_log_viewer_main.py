import os
import subprocess
import sys
from pathlib import Path

_ENTRY = Path(__file__).resolve().parents[1] / "src" / "log_viewer_main.py"

_STAYS_OPEN_S = 3


def test_the_viewer_opens_as_its_own_process(tmp_path):
    log_file = tmp_path / "kasual.log"
    log_file.write_text("2026-12-10 20:33:17  [__main__]  INFO      Running\n", encoding="utf-8")
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    env["QT_QPA_PLATFORM"] = "offscreen"
    viewer = subprocess.Popen([sys.executable, str(_ENTRY), str(log_file)],
                              env=env, cwd=tmp_path, stderr=subprocess.PIPE, text=True)
    try:
        _, errors = viewer.communicate(timeout=_STAYS_OPEN_S)
    except subprocess.TimeoutExpired:
        return
    finally:
        viewer.kill()
        viewer.wait()
    raise AssertionError(f"the viewer exited with {viewer.returncode}: {errors}")

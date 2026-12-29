#!/usr/bin/env python3
import os
import random
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'tests' / 'behavioral'))

from harness import virtual_pad  # noqa: E402
from harness.virtual_pad import VirtualPad  # noqa: E402

PLAYSTATION = 'DUALSHOCK_4'
REMOTE_COMMANDS = ('show', 'hide', 'show-menu', 'hide-menu')
RANDOM_MOVES = ['right', 'right', 'right', 'left']


def kd_environment(pad_profile: str) -> dict[str, str]:
    env = dict(os.environ)
    if pad_profile == PLAYSTATION:
        env['PYTHONPATH'] = f"{HERE / 'playstation_glyphs'}:{env.get('PYTHONPATH', '')}"
    return env


def start_kd(pad_profile: str, log) -> subprocess.Popen:
    kd = subprocess.Popen([str(REPO / 'kasual.sh')], cwd=REPO, env=kd_environment(pad_profile),
                          stdout=log, stderr=subprocess.STDOUT)
    time.sleep(8)
    tell_kd('show', log)
    time.sleep(6)
    return kd


def tell_kd(command: str, log) -> None:
    subprocess.run(['python3', str(REPO / 'src' / 'main.py'), command], cwd=REPO, stdout=log, stderr=log)


def start_app(command: str, log) -> None:
    subprocess.Popen(shlex.split(command), stdout=log, stderr=log)


def wander(pad: VirtualPad, most: int, log) -> None:
    for move in random.choices(RANDOM_MOVES, k=random.randint(1, most)):
        print('random move:', move, file=log, flush=True)
        getattr(pad, move)()
        time.sleep(0.4)


def play(pad: VirtualPad, steps: str, out: str, log) -> None:
    snaps = 0
    for step in filter(None, steps.split(',')):
        if step.startswith('w'):
            time.sleep(float(step[1:]))
        elif step in REMOTE_COMMANDS:
            tell_kd(step, log)
        elif step == 'snap':
            snaps += 1
            screenshot(out.replace('.png', f'-{snaps}.png'), log)
        elif step == 'app':
            start_app(os.environ['APP'], log)
        elif step.startswith('rand'):
            wander(pad, int(step[4:]), log)
        else:
            getattr(pad, step)()
            time.sleep(0.6)
    time.sleep(3)


def screenshot(out: str, log) -> None:
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Shell.Screenshot',
                    '--object-path', '/org/gnome/Shell/Screenshot',
                    '--method', 'org.gnome.Shell.Screenshot.Screenshot', 'false', 'false', out],
                   stdout=log, stderr=log)


def stop(kd: subprocess.Popen) -> None:
    kd.terminate()
    try:
        kd.wait(5)
    except subprocess.TimeoutExpired:
        kd.kill()


def main() -> None:
    out, steps = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else '')
    pad_profile = os.environ.get('PAD', 'XBOX_360')
    with open(Path(os.environ['KD_SHOTS_DIR']) / 'logs' / 'kd.log', 'w') as log:
        pad = VirtualPad(getattr(virtual_pad, pad_profile))
        time.sleep(1)
        kd = start_kd(pad_profile, log)
        try:
            play(pad, steps, out, log)
            screenshot(out, log)
        finally:
            stop(kd)
            pad.close()


if __name__ == '__main__':
    main()

# Testing

Two suites, deliberately separate.

## Unit suite

```bash
./test.sh       # Linux
.\test.ps1      # Windows, with the venv interpreter
```

Exercises the shared core and adapters (parsing, filtering, command building,
factory wiring, port conformance) with the OS mocked. Fast, offline,
CI-friendly; the bulk of the coverage. `./test.sh` also runs the bundled apps'
tests in `apps/*/tests`, which a bare `pytest` skips.

CI (`.github/workflows/ci.yml`) runs the unit suite on Ubuntu 24.04 and on Windows,
where the dependencies are the ones the installer ships.

## Behavioral suite

`tests/behavioral/` holds end-to-end runs of the real choreography (Kasual
Desktop launches Steam, Steam launches the game, the Home menu comes back over
it), driven through a virtual gamepad and asserted by reading window and shell
state back, without looking at pixels. The files are deliberately **not** named
`test_*.py`, so pytest never collects them: the suite is run by hand against a
live session before a release, and needs a GPU, real games and, on Linux, a Wayland
compositor. It runs on every supported compositor: KDE, GNOME, Hyprland, Sway,
COSMIC and Cinnamon, on labwc without Steam and the web kiosk, and on Windows.

```bash
./tests_behav.sh prepare        # one terminal: seed a throwaway catalog, launch KD
./tests_behav.sh run --list     # another: the scenarios and what each one needs
./tests_behav.sh run kcd        # run one, or omit the name for all
```

`prepare` seeds a throwaway directory with the scenarios' tiles and points Kasual
Desktop at it via `KD_CONFIG_DIR`, so the run neither depends on nor writes to
your real config; `prepare --empty` instead leaves it unprovisioned, for the
onboarding flow. `run` passes its arguments straight through to `run.py`.

On Windows `.\tests_behav.ps1` takes the same two commands; what it needs there is in
[tests/behavioral/README.md](../tests/behavioral/README.md#on-windows).

The suite can also run against the installed package instead of the repository,
logging the version under test. `tools/autotest/autotest.sh` runs it on several
virtual machines and desktops in turn; see
[tools/autotest/README.md](../tools/autotest/README.md).

Scenarios, the harness, per-compositor notes and the requirements of each test
are described in [tests/behavioral/README.md](../tests/behavioral/README.md).

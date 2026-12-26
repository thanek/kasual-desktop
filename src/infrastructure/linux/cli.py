"""Short questions and orders to command-line tools, which may be missing, fail or hang."""

import logging
import subprocess
from collections.abc import Sequence

logger = logging.getLogger(__name__)

_GIVE_UP_AFTER_S = 2.0


def run(argv: Sequence[str], *, must_succeed: bool = False,
        log_level: int = logging.WARNING) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(list(argv), timeout=_GIVE_UP_AFTER_S, check=must_succeed,
                              capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError) as exc:
        logger.log(log_level, "%s failed: %s", argv[0], exc)
        return None


def reply(argv: Sequence[str], *, log_level: int = logging.WARNING) -> str:
    done = run(argv, log_level=log_level)
    return done.stdout.strip() if done is not None else ""


def output(argv: Sequence[str], *, log_level: int = logging.WARNING) -> str | None:
    done = run(argv, must_succeed=True, log_level=log_level)
    return done.stdout.strip() if done is not None else None

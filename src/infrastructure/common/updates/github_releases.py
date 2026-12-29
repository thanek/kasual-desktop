"""The latest release of Kasual Desktop, as GitHub's public API tells it."""

import json
import logging
import urllib.request

from domain.updates.project_page import REPOSITORY
from domain.updates.watch import ReleaseFeed

logger = logging.getLogger(__name__)

_LATEST_RELEASE = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
_HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "kasual-desktop"}
_PATIENCE_S = 10


class GitHubReleases(ReleaseFeed):
    def latest_version(self) -> str | None:
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(_LATEST_RELEASE, headers=_HEADERS), timeout=_PATIENCE_S) as answer:
                version = json.load(answer)["tag_name"].removeprefix("v")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            logger.warning("Cannot tell the latest release: %s", exc)
            return None
        logger.info("The latest release is %s", version)
        return version

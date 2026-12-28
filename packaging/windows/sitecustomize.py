"""Keeps the packages a user installed for their own Python out of the one Kasual Desktop ships."""

import site
import sys

_USER_PACKAGES = site.getusersitepackages().casefold()

sys.path[:] = [entry for entry in sys.path if not entry.casefold().startswith(_USER_PACKAGES)]
site.ENABLE_USER_SITE = False

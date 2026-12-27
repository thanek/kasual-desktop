"""Saves the primary screen, without the pointer, to the file named on the command line.

A process of its own, because the run itself has no graphical Qt application to capture with.
"""

import sys

from PyQt6.QtGui import QGuiApplication


def main(path: str) -> int:
    app = QGuiApplication([])
    saved = app.primaryScreen().grabWindow(0).save(path)
    return 0 if saved else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))

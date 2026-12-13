"""Drop just the application's observer connection once in the nested test."""
import os
import socket
import sys
from pathlib import Path

if (os.getenv("SOBERPRO_NESTED_TEST") != "1" or
        os.getenv("DISPLAY") == os.getenv("SOBERPRO_HOST_DISPLAY")):
    raise SystemExit("Nested test only")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from soberpro.__main__ import main
from soberpro.x11 import X11
from soberpro.ui import MainWindow
from PyQt6.QtCore import QTimer

show = MainWindow.show


def hide_once(window):
    del MainWindow.show
    show(window)
    QTimer.singleShot(200, window.hide_button.click)


MainWindow.show = hide_once

observe = X11.active_game


def disconnect(self, selected):
    game = observe(self, selected)
    if game:
        X11.active_game = observe
        with socket.fromfd(self.display.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as fd:
            fd.shutdown(socket.SHUT_RDWR)
    return game


X11.active_game = disconnect
sys.exit(main())

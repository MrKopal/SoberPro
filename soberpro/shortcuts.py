"""Independent X11 passive grab plus a compositor-invokable IPC command."""

from PyQt6.QtCore import QObject
from .x11 import X11, parse_shortcut


class QuickShortcut(QObject):
    def __init__(self, suite, toggle):
        super().__init__(suite)
        self.s = suite
        self.keys = X11()
        self.keys.shortcut.connect(toggle)
        self.keys.shortcut_error.connect(self.error)
        self.keys.failure.connect(self.error)
        self.active = False
        suite.preferences.quick_apply.clicked.connect(self.apply)
        self.configure(suite.window.settings.quick_shortcut)

    def error(self, text):
        self.s.preferences.quick_status.setText(text + " · Skrót systemowy: soberpro quick")

    def apply(self):
        self.configure(self.s.preferences.quick_key.text().strip())

    def configure(self, text):
        cfg = self.s.window.settings
        try:
            if text:
                if cfg.shortcut and parse_shortcut(text) == parse_shortcut(cfg.shortcut):
                    raise ValueError("Skrót jest już przypisany do celownika.")
                self.keys.bind(text)
            if not text or not self.active:
                self.keys.unbind()
        except ValueError as exc:
            self.error(str(exc))
            return
        if cfg.quick_shortcut != text:
            cfg.quick_shortcut = text
            self.s.window.changed.emit()
        self.s.preferences.quick_status.setText(
            "W grze · " + text if text else "Skrót wyłączony · użyj soberpro quick"
        )

    def sync(self, active):
        if self.keys.alive:
            self.keys.drain()
        if self.active == active:
            return
        self.active = active
        if active:
            if not self.keys.alive:
                self.keys.reopen()
            self.configure(self.s.window.settings.quick_shortcut)
        elif self.keys.alive:
            self.keys.unbind()

    def close(self):
        self.keys.close()

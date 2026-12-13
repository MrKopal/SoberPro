import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from soberpro.ui import MainWindow
from soberpro.launcher import Launcher
from unittest.mock import Mock
from soberpro.settings import Settings, load, save
from soberpro.overlay import Renderer

APP = QApplication.instance() or QApplication([])


class ThemeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(
            os.environ,
            XDG_CURRENT_DESKTOP="labwc",
            XDG_CACHE_HOME=str(self.root / "cache"),
            XDG_STATE_HOME=str(self.root / "state"),
            XDG_CONFIG_HOME=str(self.root / "config"),
        )
        env.start()
        self.addCleanup(env.stop)
        self.kde = self.root / "config/kdeglobals"
        self.kde.parent.mkdir()
        self.kde.write_text(
            "[General]\nAccentColor=20,90,180\n[Colors:Window]\n"
            "BackgroundNormal=12,24,36\nForegroundNormal=240,240,240\n"
        )
        self.palette = {
            "mode": "dark",
            "colors": {
                "dark": {"primary": "#98eecc", "surface": "#111212", "on_surface": "#fafafa"},
                "light": {"primary": "#00745a", "surface": "#f5fff0", "on_surface": "#000000"},
            },
        }

    def window(self):
        s = Settings(color="#12a344")
        w = MainWindow(s, Renderer(s))
        self.addCleanup(w.deleteLater)
        return w

    def test_hide_only_after_confirmation(self):
        w = self.window()
        launcher = Launcher(Mock(alive=True))
        launcher.game_confirmed.connect(w.game_confirmed)
        launcher.finished.connect(w.launch_finished)
        w.show()
        launcher.x11.games.return_value = [object()]
        launcher.verify()
        self.assertTrue(w.isVisible())
        w.advanced.open()
        w.auto_hide.click()
        save(w.settings, self.root / "config.json")
        self.assertTrue(load(self.root / "config.json").auto_hide)
        launcher.x11.games.return_value = []
        launcher.remaining = 1
        launcher.verify()
        self.assertTrue(w.isVisible())
        launcher.child = Mock()
        launcher.child.poll.return_value = 0
        launcher.verify()
        self.assertTrue(w.isVisible())
        launcher.x11.games.return_value = [object()]
        launcher.verify()
        self.assertFalse(w.isVisible() or w.advanced.isVisible())
        w.show()
        self.assertTrue(w.isVisible())
        w.hide_button.click()
        self.assertFalse(w.isVisible())

    def await_color(self, window, expected):
        # A file watch can fall back to polling. Wait for the observable result
        # while dispatching Qt events, including on loaded CI desktops.
        for _ in range(100):
            if window.theme.colors["primary"] == expected:
                return
            QTest.qWait(25)
        self.assertEqual(window.theme.colors["primary"], expected)

    def test_dynamic_replacement_and_manual_override(self):
        w = self.window()
        self.assertEqual(w.theme.source, "KDE")
        f = self.root / "cache/dms/dms-colors.json"
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps(self.palette))
        self.await_color(w, "#98eecc")
        session = self.root / "state/dms/session.json"
        session.parent.mkdir(parents=True)
        session.write_text('{"isLightMode":true}')
        self.await_color(w, "#00745a")
        f.write_text("{")
        QTest.qWait(400)
        self.assertEqual(w.theme.colors["primary"], "#00745a")
        for color in ("#a12341", "#025560"):
            self.palette["colors"]["light"]["primary"] = color
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.palette))
            tmp.replace(f)
            self.await_color(w, color)
        w.themes.setCurrentIndex(w.themes.findData("amber"))
        save(w.settings, self.root / "config.json")
        self.assertEqual(load(self.root / "config.json").theme, "amber")
        f.unlink()
        QTest.qWait(400)
        self.assertEqual(w.theme.source, "Bursztyn")
        self.assertEqual(w.settings.color, "#12a344")

    def test_kde_priority_and_legacy_dms(self):
        os.environ["XDG_CURRENT_DESKTOP"] = "KDE"
        file = self.root / "cache/DankMaterialShell/dms-colors.json"
        file.parent.mkdir(parents=True)
        file.write_text(json.dumps(self.palette))
        w = self.window()
        self.assertEqual(w.theme.colors["primary"], "#145ab4")
        self.kde.write_text(self.kde.read_text().replace("20,90,180", "255,128,64"))
        self.await_color(w, "#ff8040")
        w.themes.setCurrentIndex(w.themes.findData("dms"))
        self.assertEqual(w.theme.source, "DMS")
        self.assertEqual(json.loads(file.read_text()), self.palette)
        file.unlink()
        self.await_color(w, "#ff8040")
        self.assertEqual(w.theme.source, "KDE")

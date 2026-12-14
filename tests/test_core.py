import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QRect, QRectF
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QApplication

from soberpro.launcher import Launcher, launch_arguments, validate_url
from soberpro.overlay import Renderer, qt_game_rect, read_png
from soberpro.settings import Settings, load, save
from soberpro.x11 import GameWindow, parse_shortcut

APP = QApplication.instance() or QApplication([])


class ConfigurationTests(unittest.TestCase):
    def test_migration(self):
        s = Settings.from_dict(
            dict(
                version=1,
                mode="Center Lock",
                lock_enabled=True,
                lock_action="Center Lock",
                lock_shortcut="F9",
                preset="PNG",
                image="/tmp/x.png",
                size=67,
                opacity=73,
                shortcut="Alt+F8",
                offset_x=-4,
            )
        )
        self.assertEqual(
            (s.version, s.enabled, s.image, s.preset, s.size, s.opacity, s.shortcut, s.offset_x),
            (2, True, "/tmp/x.png", "PNG", 67, 73, "Alt+F8", -4),
        )
        self.assertFalse(any("lock" in name for name in vars(s)))

    def test_toggle_only_two_states(self):
        from soberpro.ui import MainWindow

        s = Settings()
        window = MainWindow(s, Renderer(s))
        window.switch.click()
        self.assertFalse(s.enabled)
        window.toggle()
        self.assertTrue(s.enabled and window.switch.isChecked())
        window.tiles["Kitten"].click()
        window.favorite.click()
        self.assertEqual(Settings.from_dict(vars(s)).favorites, ["Kitten"])

    def test_legacy_disabled_remains_invisible(self):
        self.assertFalse(
            Settings.from_dict(dict(mode="Disabled", enabled=True, lock_enabled=True)).enabled
        )

    def test_old_configuration_and_shortcut_defaults(self):
        settings = Settings.from_dict({"mode": "Disabled", "shortcut": "Ctrl+F8"})
        self.assertFalse(settings.enabled)
        self.assertEqual(settings.shortcut, "Ctrl+F8")

    def test_roundtrip_and_bounds(self):
        settings = Settings.from_dict(
            {
                "size": 999999,
                "offset_x": -99999,
                "opacity": 37,
                "mode": "bad",
                "shortcut": "Ctrl+F8",
            }
        )
        self.assertEqual((settings.size, settings.offset_x, settings.mode), (512, -2000, "Enabled"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            save(settings, path)
            self.assertEqual(load(path), settings)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_corruption_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text("{bad")
            self.assertEqual(load(path), Settings())
            save(Settings(), path)
            self.assertEqual(path.with_name("config.json.invalid").read_text(), "{bad")

    def test_wrong_types(self):
        self.assertEqual(Settings.from_dict({"size": True, "opacity": "20"}).opacity, 100)
        with self.assertRaises(ValueError):
            Settings.from_dict({"version": 200})


class RenderingTests(unittest.TestCase):
    def test_every_design(self):
        from soberpro.library import PRESETS

        shapes = set()
        for name in PRESETS:
            s = Settings(preset=name, size=48)
            r = Renderer(s)
            first = r.render()
            shape = first.constBits().asstring(first.sizeInBytes())
            self.assertTrue(any(shape), name)
            self.assertNotIn(shape, shapes, name)
            shapes.add(shape)
            s.color = "#dd00ff"
            self.assertNotEqual(first, r.render(), name)
            s.opacity = 0
            image = r.render(1.5)
            self.assertFalse(any(image.constBits().asstring(image.sizeInBytes())), name)
        self.assertGreaterEqual(len(shapes), 60)

    def test_png_import_preserves_color(self):
        from soberpro.ui import MainWindow

        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "art.png"
            image = QImage(30, 20, QImage.Format.Format_ARGB32)
            image.fill(QColor("#fd1240"))
            self.assertTrue(image.save(str(src)))
            s = Settings()
            r = Renderer(s)
            window = MainWindow(s, r)
            with (
                patch("soberpro.overlay.DATA", Path(d)),
                patch(
                    "soberpro.ui.QFileDialog.getOpenFileName", return_value=(str(src), "PNG")
                ),
            ):
                window.import_image()
            src.unlink()
            self.assertTrue(Path(s.image).is_file())
            window.assign("color", "#00ff00")
            self.assertEqual(r.render().pixelColor(24, 24).name(), "#fd1240")
            window.tiles["Heart"].click()
            window.tiles["PNG"].click()
            self.assertEqual(s.preset, "PNG")

    def test_alpha_and_cache(self):
        settings = Settings(preset="Dot", size=24, opacity=50)
        renderer = Renderer(settings)
        image = renderer.render(2)
        self.assertEqual(image.devicePixelRatio(), 2)
        self.assertEqual(image.pixelColor(32, 32).alpha(), 127)
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(renderer.render(2).cacheKey(), image.cacheKey())
        settings.opacity = 0
        self.assertEqual(renderer.render(2).pixelColor(32, 32).alpha(), 0)

    def test_non_square_png(self):
        image = QImage(20, 10, QImage.Format.Format_ARGB32)
        image.fill(QColor(255, 0, 0, 128))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.png"
            self.assertTrue(image.save(str(path)))
            renderer = Renderer(Settings(preset="PNG", size=40))
            renderer.image = read_png(path)
            output = renderer.render()
            self.assertEqual(output.pixelColor(24, 24).alpha(), 128)
            self.assertEqual(output.pixelColor(24, 5).alpha(), 0)
            path.write_bytes(b"not an image")
            with self.assertRaises(ValueError):
                read_png(path)

    def test_monitor_origin_not_globally_scaled(self):
        class Screen:
            def name(self):
                return "left"

            def geometry(self):
                return QRect(-1280, 0, 1280, 720)

        game = GameWindow(1, "", -1800, 150, 600, 300)
        rectangle = qt_game_rect(game, {"left": (-1920, 0, 1920, 1080)}, [Screen()])
        self.assertEqual(rectangle, QRectF(-1200, 100, 400, 200))
        self.assertIsNone(qt_game_rect(game, {}, [Screen(), Screen()]))


class LauncherTests(unittest.TestCase):
    def test_arguments_and_url_validation(self):
        self.assertEqual(
            launch_arguments(), ["run", "--socket=x11", "--nosocket=wayland", "org.vinegarhq.Sober"]
        )
        url = "roblox-player:1+launchmode:play+gameinfo:$(not-a-command)"
        arguments = launch_arguments(url, "user")
        self.assertIn("--user", arguments)
        self.assertEqual(arguments[-2], url)
        self.assertEqual(arguments.count(url), 1)
        for invalid in ("https://roblox.com/games/1", "file:///tmp/foo", "roblox:\ninvalid"):
            with self.assertRaises(ValueError):
                validate_url(invalid)

    def test_existing_unverified_instance_never_spawned(self):
        class X11:
            def games(self, mapped_only=True):
                return []

        launcher = Launcher(X11())
        messages = []
        launcher.status.connect(messages.append)
        with patch.object(launcher, "spawn") as spawn:
            launcher.instances(0, "org.vinegarhq.Sober\t12345\n")
            spawn.assert_not_called()
        self.assertIn("Zamknij Sober", messages[-1])

    def test_existing_verified_instance_attaches(self):
        class X11:
            def games(self, mapped_only=True):
                return [object()]

        launcher = Launcher(X11())
        with patch.object(launcher, "spawn") as spawn:
            launcher.instances(0, "org.vinegarhq.Sober\t12345\n")
            spawn.assert_not_called()
            launcher.url = "roblox:test"
            launcher.instances(0, "org.vinegarhq.Sober\t12345\n")
            # URI handoff must never launch a second Flatpak.
            spawn.assert_not_called()

    def test_installation_selection_and_missing_sober(self):
        launcher = Launcher(None)
        with patch.object(launcher, "query") as query:
            launcher.installed(0, "other.app\tsystem\n")
            query.assert_not_called()
            launcher.installed(0, "org.vinegarhq.Sober\tsystem\norg.vinegarhq.Sober\tuser\n")
            self.assertEqual(launcher.installation, "user")
            query.assert_called_once()

    def test_timeout_does_not_claim_success(self):
        class X11:
            alive = True

            def games(self, mapped_only=True):
                return []

        launcher = Launcher(X11())
        messages = []
        launcher.status.connect(messages.append)
        launcher.remaining = 1
        launcher.verify()
        self.assertIn("Backend niepotwierdzony", messages[-1])

    def test_flatpak_failure_and_transient_x11(self):
        from unittest.mock import Mock

        x11 = Mock(alive=True)
        x11.games.side_effect = [OSError(), [], [object()]]
        launcher = Launcher(x11)
        messages = []
        launcher.status.connect(messages.append)
        with patch("soberpro.launcher.subprocess.Popen") as popen:
            # A finished process keeps returning its exit code on every timer tick.
            first, second = Mock(returncode=None), Mock(returncode=None)
            first.poll.side_effect = lambda: first.returncode
            second.poll.side_effect = lambda: second.returncode
            popen.side_effect = [first, second]
            launcher.installation = "system"
            launcher.spawn()
            self.assertEqual(popen.call_args.args[0], ["flatpak", *launch_arguments()])
            self.assertTrue(launcher.wait_timer.isActive())
            first.returncode = 42
            launcher.verify()
            self.assertIn("42", messages[-1])
            self.assertFalse(launcher.wait_timer.isActive())
            launcher.spawn()
            self.assertIn("Potwierdzono", messages[-1])
            launcher.reap()
            self.assertEqual(launcher.children, [second])
            second.returncode = 0
            launcher.reap()
            self.assertFalse(launcher.reaper.isActive())
            self.assertEqual(launcher.children, [])

    def test_instance_disappears_during_start(self):
        from unittest.mock import Mock

        x11 = Mock()
        x11.games.return_value = []
        launcher = Launcher(x11)
        launcher.busy = True
        with (
            patch("soberpro.launcher.QTimer.singleShot") as timer,
            patch.object(launcher, "spawn") as spawn,
            patch.object(launcher, "query") as query,
        ):
            launcher.instances(0, "org.vinegarhq.Sober\t12345\n")
            spawn.assert_not_called()
            timer.call_args.args[1]()
            query.call_args.args[1](0, "")
            spawn.assert_called_once()

    def test_ambiguous_instances_and_installations_do_not_spawn(self):
        class X11:
            def games(self, mapped_only=True):
                return [object()]

        launcher = Launcher(X11())
        with patch.object(launcher, "spawn") as spawn:
            launcher.instances(0, "org.vinegarhq.Sober\t1\norg.vinegarhq.Sober\t2\n")
            spawn.assert_not_called()
            launcher.url = "roblox:test"
            launcher.multiple_installations = True
            launcher.instances(0, "org.vinegarhq.Sober\t1\n")
            spawn.assert_not_called()


class ShortcutTests(unittest.TestCase):
    def test_valid_and_invalid(self):
        self.assertTrue(parse_shortcut("F8")[0])
        self.assertTrue(parse_shortcut("Ctrl+Alt+F8")[1])
        for text in ("Shift", "nonsense", "a", "Hyper+F8", ""):
            with self.assertRaises(ValueError):
                parse_shortcut(text)


if __name__ == "__main__":
    unittest.main()

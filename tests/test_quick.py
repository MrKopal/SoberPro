import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest

from soberpro.application import SoberPro
from soberpro.launcher import Launcher
from soberpro.overlay import Renderer
from soberpro.quick import Panel, placement
from soberpro.roblox import Game, Server, join_url
from soberpro.settings import Settings
from soberpro.ui import MainWindow
from soberpro.tracking import Visit

APP = QApplication.instance() or QApplication([])
JOB = "12345678-0012-3456-7890-123456789abc"
OTHER = "22345678-0012-3456-7890-123456789abc"


class QuickTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        cfg = Settings(theme="forest", tracking=False)
        self.w = MainWindow(cfg, Renderer(cfg))
        self.addCleanup(self.w.deleteLater)
        self.launcher = Launcher(Mock(xwayland=True))
        with patch("soberpro.application.Monitor.poll", return_value=(True, 0, None)):
            self.s = SoberPro(self.w, self.launcher, Path(temp.name) / "db")
            self.s.check.stop()
            self.wait()
        self.addCleanup(self.s.close_services)
        self.s.current = Game(10, 20, "Game", capacity=40)
        self.s.visit = Visit(10, JOB)
        self.s.start_clock = time.monotonic()
        self.s.api.servers = Mock(return_value=([Server(JOB, 2, 40), Server(OTHER, 2, 40)], ""))
        self.launcher.start = Mock()
        self.p = Panel(self.s)
        self.addCleanup(self.p.deleteLater)
        self.addCleanup(self.p.dismiss, False)
        self.p.present(None)
        QTest.qWait(20)

    def wait(self):
        for _ in range(100):
            QTest.qWait(10)
            if not self.s.work.pending and not self.s.local.pending:
                return
        self.fail("worker timeout")

    def test_shortcut_preserves_previous_binding_on_conflict(self):
        from soberpro.shortcuts import QuickShortcut

        with patch("soberpro.shortcuts.X11") as backend:
            control = QuickShortcut(self.s, Mock())
            control.sync(True)
            backend.return_value.bind.assert_called_with("F9")
            control.configure("F8")
            self.assertEqual(self.w.settings.quick_shortcut, "F9")
            self.assertIn("celownika", self.s.preferences.quick_status.text())
            backend.return_value.bind.side_effect = ValueError("Konflikt")
            control.configure("Ctrl+F10")
            self.assertEqual(self.w.settings.quick_shortcut, "F9")
            self.assertIn("Konflikt", self.s.preferences.quick_status.text())
            control.configure("")
            self.assertEqual(self.w.settings.quick_shortcut, "")
            control.close()
        cfg = Settings.from_dict({"shortcut": "F9"})
        self.assertEqual((cfg.shortcut, cfg.quick_shortcut), ("F9", ""))

    def test_contact_button_targets_confirmed_job_only(self):
        from soberpro.friends import Friend

        profile = Friend(25, "example", "Player", status=2, game="Test", place=74, job=OTHER)
        self.p.contacts.service.check = Mock(return_value=(Game(74, None, "Test"), OTHER))
        self.p.contacts.join(profile)
        self.p.contacts.join(profile)
        self.wait()
        self.launcher.start.assert_called_once_with(join_url(74, OTHER), internal=True)

    def test_preset_switch_escape_and_hidden_main(self):
        self.assertFalse(self.w.isVisible())
        self.p.actions[4].click()
        self.p.tiles["Ring"].click()
        self.assertEqual(self.w.settings.preset, "Ring")
        self.p.toggle.click()
        self.assertFalse(self.w.settings.enabled)
        self.w.theme.choice = "amber"
        self.w.theme.refresh()
        QTest.keyClick(self.p, Qt.Key.Key_Escape)
        QTest.qWait(30)
        self.assertFalse(self.p.isVisible())
        self.assertFalse(self.p.timer.isActive())

    def test_dynamic_capacity_and_shared_filters(self):
        self.p.browse()
        self.wait()
        b = self.p.browser
        self.assertEqual(b.low.maximum(), 40)
        b.picks[2].click()
        self.s.browse(self.s.current)
        self.wait()
        self.assertEqual(b.filters(), self.s.browser.filters())
        self.assertEqual(len(self.s.browser.eligible()), 2)
        self.s.browse(Game(11, 21, "Other", capacity=60))
        self.assertEqual(self.s.browser.filters().mode, "all")
        self.assertEqual(self.s.browser.low.maximum(), 60)

    def test_hop_exact_duplicate_click_and_return(self):
        self.p.browse("exact")
        self.wait()
        b = self.p.browser
        self.assertEqual([x.job for x in b.eligible()], [OTHER])
        b.join.click()
        b.join.click()
        self.wait()
        self.launcher.start.assert_called_once_with(join_url(10, OTHER), internal=True)
        self.p.finished(True)
        self.assertFalse(self.p.isVisible())
        self.s.visit = Visit(10, OTHER)
        self.p.present(None)
        self.wait()
        self.assertEqual(self.p.stack.currentIndex(), 2)
        self.assertEqual(b.filters().low, 2)
        self.assertEqual([x.job for x in b.eligible()], [JOB])

    def test_moving_page_hop_selects_from_fresh_matches_only(self):
        new = Server("32345678-0012-3456-7890-123456789abc", 2, 40)
        self.p.browse("exact")
        self.wait()
        b = self.p.browser
        self.s.api.servers.return_value = ([Server(JOB, 2, 40), new], "")
        b.join.click()
        self.wait()
        self.launcher.start.assert_called_once_with(join_url(10, new.job), internal=True)
        self.assertNotIn(OTHER, b.scan.rows)

    def test_manual_job_is_never_replaced_on_page_change(self):
        new = Server("32345678-0012-3456-7890-123456789abc", 2, 40)
        self.p.browse("exact")
        self.wait()
        b = self.p.browser
        self.s.api.servers.return_value = ([new], "")
        b.verify(b.eligible()[0])
        self.wait()
        self.launcher.start.assert_not_called()
        self.assertNotIn(OTHER, b.scan.rows)

    def test_population_changes_and_dismiss_during_preflight(self):
        self.p.browse("exact")
        self.wait()
        self.s.api.servers.return_value = ([Server(OTHER, 3, 40)], "")
        self.p.browser.join.click()
        self.wait()
        self.launcher.start.assert_not_called()
        self.assertEqual(self.p.browser.eligible(), [])
        self.s.api.servers.return_value = ([Server(OTHER, 2, 40)], "")
        self.p.browser.first()
        self.wait()
        self.p.browser.join.click()
        self.p.dismiss(False)
        self.wait()
        self.launcher.start.assert_not_called()

    def test_negative_monitor_and_small_screen(self):
        screen = QRect(-1400, 0, 1400, 900)
        rect = placement(QRect(-1200, 100, 800, 600), screen, QSize(600, 411))
        self.assertTrue(screen.contains(rect))
        self.assertLess(abs(rect.center().x() + 800), 3)
        tiny = QRect(1000, 10, 480, 400)
        self.assertEqual(placement(tiny, tiny, QSize(630, 630)), tiny)

    def test_rejoin_requires_exact_visit_and_restores_focus(self):
        self.p.actions[3].click()
        self.launcher.start.assert_called_once_with(join_url(10, JOB), internal=True)
        self.s.visit = Visit(10, "")
        self.p.rejoin()
        self.assertEqual(self.launcher.start.call_count, 1)
        self.p.game_id = 912
        QTest.keyClick(self.p, Qt.Key.Key_Escape)
        self.launcher.x11.activate_game.assert_called_once_with(912)

    def test_public_friends_search_and_join(self):
        from PyQt6.QtWidgets import QPushButton
        self.p.actions[1].click()
        self.wait()
        c = self.p.contacts
        self.s.api.request = Mock(side_effect=[{"data": [{"id": 123}]}, {}])
        visible = {"userId": 123, "userPresenceType": 2, "placeId": 10, "gameId": OTHER}
        self.s.api.public_post = Mock(side_effect=[
            {"data": [{"id": 123, "name": "example", "displayName": "Player"}]},
            {"userPresences": [visible]}, {"userPresences": [visible]},
        ])
        c.field.setText("555")
        c.public.click()
        self.wait()
        self.assertEqual(c.data["ids"], [])
        c.field.setText("@exa")
        APP.processEvents()
        next(b for b in c.findChildren(QPushButton) if b.text() == "Dołącz" and b.isVisible()).click()
        self.wait()
        self.launcher.start.assert_called_once_with(join_url(10, OTHER), internal=True)

    def test_f9_signal_toggles_game_panel(self):
        from soberpro.quick import QuickController

        self.p.dismiss(False)
        game = Mock(xid=205)
        self.launcher.x11.active_game.return_value = game
        self.launcher.x11.games.return_value = [game]
        with patch("soberpro.shortcuts.X11") as backend, patch("soberpro.quick.qt_game_rect", return_value=None):
            quick = QuickController(self.s)
            quick.panel = self.p
            quick.sync(game)
            backend.return_value.bind.assert_called_with("F9")
            press = backend.return_value.shortcut.connect.call_args.args[0]
            press()
            self.assertTrue(quick.visible())
            press()
            self.assertFalse(quick.visible())
            self.launcher.x11.activate_game.assert_called_once_with(205)
            quick.keys.close()

    def quota(self):
        import json
        from soberpro.roblox import Client

        # A filtered desktop join consumed two reads. Opening F9 costs the third.
        api = self.s.api = self.s.discovery.api = Client(Mock(return_value=json.dumps({
            "data": [{"id": job, "playing": 1, "maxPlayers": 12} for job in (JOB, OTHER)]
        }).encode()))
        api.pages.extend([time.monotonic() - 18, time.monotonic() - 17])
        self.p.actions[2].click()
        self.wait()
        b = self.p.browser
        b.picks[1].click()
        QTest.qWait(30)
        self.assertEqual(len(api.pages), 3)
        return b, api

    def test_quick_filtered_row_at_quota(self):
        from PyQt6.QtWidgets import QPushButton

        b, api = self.quota()
        row = next(btn for btn in b.findChildren(QPushButton)
                   if btn.accessibleName() == "Dołącz do " + OTHER and btn.isVisible())
        row.click()
        self.wait()
        self.assertEqual(api.fetch.call_count, 1)
        self.assertNotEqual(b.scan.state, "rate", b.status.text())
        self.launcher.start.assert_called_once_with(join_url(10, OTHER), internal=True)

    def test_quick_expired_at_quota_resumes_once(self):
        b, api = self.quota()
        api.cache.clear()
        b.join.click()
        b.join.click()
        self.wait()
        self.launcher.start.assert_not_called()
        self.assertEqual(b.scan.state, "checking", b.status.text())
        self.assertTrue(b.cancel.isVisible())
        api.pages.clear()
        QTest.qWait(1200)
        self.wait()
        self.assertEqual(api.fetch.call_count, 2)
        self.launcher.start.assert_called_once_with(join_url(10, OTHER), internal=True)

    def test_quick_queued_verification_dismissed(self):
        b, api = self.quota()
        api.cache.clear()
        b.join.click()
        self.wait()
        self.assertEqual(b.scan.state, "checking", b.status.text())
        self.p.dismiss(False)
        api.pages.clear()
        QTest.qWait(1200)
        self.assertEqual(api.fetch.call_count, 1)
        self.launcher.start.assert_not_called()

    def test_quick_wait_does_not_follow_a_changed_session(self):
        b, api = self.quota()
        api.cache.clear()
        b.join.click()
        self.wait()
        self.assertTrue(b.retry_timer.isActive())
        self.s.visit = Visit(10, OTHER)
        api.pages.clear()
        b.retry_tick()
        self.wait()
        self.launcher.start.assert_not_called()
        self.assertIn("Sesja zmieniła się", b.detail.text())

    def test_quick_rate_cannot_be_extended_indefinitely(self):
        b, api = self.quota()
        api.cache.clear()
        b.join.click()
        self.wait()
        self.assertTrue(b.retry_timer.isActive())
        api.resume["games.roblox.com"] = time.monotonic() + 180
        b.retry_tick()
        self.assertFalse(b.retry_timer.isActive())
        self.assertEqual(b.scan.state, "rate")
        self.launcher.start.assert_not_called()

    def test_quick_retry_aborts_if_occupancy_changed(self):
        b, api = self.quota()
        api.cache.clear()
        b.join.click()
        self.wait()
        api.fetch.return_value = b'{"data":[]}'
        api.pages.clear()
        b.retry_tick()
        self.wait()
        self.assertFalse(b.eligible())
        self.launcher.start.assert_not_called()

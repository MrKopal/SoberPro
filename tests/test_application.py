import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtNetwork import QLocalServer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox, QPushButton

from soberpro.discovery import filtered
from soberpro.launcher import Launcher
from soberpro.overlay import Renderer
from soberpro.roblox import ApiError, Game, Server, join_url
from soberpro.settings import Settings
from soberpro.application import SoberPro
from soberpro.tracking import Visit

APP = QApplication.instance() or QApplication([])
JOB = "12345678-0012-3456-7890-123456789abc"
OTHER = "22345678-0012-3456-7890-123456789abc"
GAME = Game(101, 202, "<b>Example</b>")
ROWS = [Server(JOB, 1, 10), Server(OTHER, 9, 10)]


class SoberProTests(unittest.TestCase):
    def setUp(self):
        from soberpro.ui import MainWindow

        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name)
        self.cfg = Settings(theme="forest")
        self.w = MainWindow(self.cfg, Renderer(self.cfg))
        self.addCleanup(self.w.deleteLater)
        self.launcher = Launcher(Mock(xwayland=True))
        with patch("soberpro.application.Monitor.poll", return_value=(True, 0, None)):
            self.s = SoberPro(self.w, self.launcher, self.path / "db")
            self.s.check.stop()
            self.w.show()
            self.wait(self.s.local)
        self.addCleanup(self.s.close_services)

    def test_vulkan_feedback_matches_current_process(self):
        ui = self.s.preferences
        self.launcher.gpu_pid = 200
        self.s.monitor.reader.vulkan_id = "8086:9bca"
        self.s.monitor.instance = ["sober", "1", "199"]
        ui.last_launch()
        self.assertNotIn("Vulkan w logu gry", ui.gpu_info.text())
        self.s.monitor.instance[2] = "200"
        ui.last_launch()
        self.assertIn("Vulkan w logu gry", ui.gpu_info.text())

    def test_graphics_preferences(self):
        from soberpro.gpu import GPU
        card = GPU("0000:01:00.0", "10de:1f91", "GTX", "nvidia", "dedicated", "")
        ui = self.s.preferences
        with patch("soberpro.gpu.detect", return_value=[card]):
            ui.scan_gpu()
        ui.gpu_mode.setCurrentIndex(ui.gpu_mode.findData("manual"))
        ui.gpu_device.setCurrentIndex(1)
        ui.choose_gpu()
        self.assertEqual((self.cfg.gpu_mode, self.cfg.gpu_id), ("manual", card.key))
        with patch("soberpro.gpu.detect", return_value=[]):
            ui.scan_gpu()
        self.assertIn("Brak zapisanej", ui.next_gpu.text())
        self.assertEqual(self.cfg.gpu_id, card.key)
        ui.reset_gpu()
        self.assertEqual((self.cfg.gpu_mode, self.cfg.gpu_id), ("auto", ""))

    def wait(self, queue):
        for _ in range(100):
            QTest.qWait(15)
            if not queue.pending:
                return
        self.fail("worker timeout")

    def test_all_pages_theme_and_offline(self):
        for i in range(9):
            self.s.nav.button(i).click()
            self.assertEqual(self.s.stack.currentIndex(), i)
        self.w.themes.setCurrentIndex(self.w.themes.findData("paper"))
        self.assertEqual(self.cfg.theme, "paper")
        self.s.api.discover = Mock(side_effect=ApiError("offline"))
        self.s.explorer.open("game")
        self.wait(self.s.work)
        self.assertEqual(self.s.explorer.info.text(), "offline")
        self.s.go(1)
        self.w.switch.click()
        self.assertFalse(self.cfg.enabled)

    def test_obsolete_results_and_expired_selection(self):
        with patch.object(self.s.work, "submit") as submit, patch.object(self.s, "play") as play:
            self.s.browse(GAME)
            stop = self.s.browser.scan.stop
            complete = submit.call_args.args[1]
            self.s.go(0)
            self.assertTrue(stop.is_set())
            complete((ROWS, "cursor"), "")
            self.assertFalse(self.s.browser.scan.rows)
            self.s.browse(GAME)
            submit.call_args.args[1]((ROWS, ""), "")
            self.s.browser.scan.loaded[JOB] -= 21
            self.s.browser.verify(ROWS[0])
            play.assert_not_called()
            self.assertIn("Odśwież", self.s.browser.detail.text())

    def test_next_fetches_one_more_page_and_goes_back_locally(self):
        rows = [Server(f"{i:08x}-0012-3456-7890-123456789abc", 2, 25) for i in range(10)]
        self.s.api.servers = Mock(side_effect=[(rows[:8], "page-two"), (rows[8:], "")])
        self.s.browse(GAME)
        self.wait(self.s.work)
        b = self.s.browser
        self.assertTrue(b.forward.isEnabled())
        b.forward.click()
        b.forward.click()
        self.wait(self.s.work)
        self.assertEqual(b.offset, 8)
        self.assertEqual(b.eligible()[b.offset:], rows[8:])
        self.assertFalse(b.forward.isEnabled())
        b.back.click()
        self.assertEqual(b.offset, 0)
        b.forward.click()
        self.assertEqual(b.offset, 8)
        self.assertEqual(self.s.api.servers.call_count, 2)

    def test_filter_changes_do_not_restart_identical_page_request(self):
        with patch.object(self.s.work, "submit") as submit:
            self.s.browse(GAME)
            b = self.s.browser
            complete = submit.call_args.args[1]
            b.exact(3)
            b.exact(1)
            submit.assert_called_once()
            complete((ROWS, ""), "")
            self.assertEqual(b.eligible(), ROWS[:1])

    def test_expired_result_rechecks_selected_job_once(self):
        self.s.api.servers = Mock(return_value=(ROWS, ""))
        self.s.browse(GAME)
        self.wait(self.s.work)
        b = self.s.browser
        with patch.object(self.s, "play") as play:
            b.scan.loaded[JOB] -= 21
            b.verify(ROWS[0])
            b.verify(ROWS[1])
            self.wait(self.s.work)
            play.assert_called_once_with(GAME, JOB)
            self.assertEqual(self.s.api.servers.call_count, 2)
            self.assertTrue(self.s.api.servers.call_args.kwargs["fresh"])
            play.reset_mock()
            self.s.api.servers.return_value = (ROWS[1:], "")
            b.scan.loaded[JOB] -= 21
            b.verify(ROWS[0])
            self.wait(self.s.work)
            play.assert_not_called()

    def test_failed_or_repeated_refresh_keeps_valid_rows(self):
        self.s.api.servers = Mock(side_effect=[(ROWS, "more"), ApiError("Limit list serwerów.")])
        self.s.browse(GAME)
        self.wait(self.s.work)
        b = self.s.browser
        b.reload.click()
        b.reload.click()
        self.wait(self.s.work)
        self.assertEqual(self.s.api.servers.call_count, 2)
        self.assertEqual(b.eligible(), ROWS)
        self.assertEqual(b.scan.cursor, "more")
        self.assertEqual(b.scan.state, "rate")

    def test_search_favourite_and_real_join_button(self):
        self.s.api.discover = Mock(return_value=[GAME])
        self.s.api.icons = Mock(return_value={})
        self.s.api.servers = Mock(return_value=(ROWS, "cursor"))
        self.s.explorer.open("example")
        self.wait(self.s.work)
        star = self.s.explorer.stars[101]
        self.assertFalse(star.icon().isNull())
        star.click()
        self.assertEqual(self.s.store.favourites()[0]["place"], 101)
        self.s.browse(GAME)
        self.wait(self.s.work)
        self.s.browser.more.click()
        self.wait(self.s.work)
        self.s.api.servers.assert_called_with(101, False, "cursor", fresh=False, hide_full=True, stop=self.s.browser.scan.stop, preflight=False)
        APP.processEvents()  # Qt queues visibility changes for newly inserted rows.
        target = next(
            b
            for b in self.s.browser.findChildren(QPushButton)
            if b.accessibleName() == "Dołącz do " + OTHER and b.isVisible()
        )
        # Exercise the actual launcher up to its subprocess boundary.
        with (
            patch.dict(os.environ, DISPLAY=":test"),
            patch("shutil.which", return_value="flatpak"),
            patch("soberpro.launcher.subprocess.Popen") as popen,
        ):
            self.launcher.x11.games.return_value = []
            self.launcher.query = lambda args, fn: fn(
                0, "org.vinegarhq.Sober\tuser" if args[0] == "list" else ""
            )
            popen.return_value.poll.return_value = None
            target.click()
            self.launcher.x11.games.return_value = [Mock(xid=8)]
            self.launcher.verify()
            self.assertEqual(popen.call_args.args[0][-3:], ["@@u", join_url(101, OTHER), "@@"])
        self.assertEqual(self.s.store.history(), [])
        self.s.monitor.instance = ["sober", "1", str(popen.return_value.pid)]
        self.s.observed((True, 1, Visit(101, JOB)), "")
        self.assertIn("innym serwerem", self.s.banner.text())
        self.assertEqual(self.s.store.history()[0]["job"], JOB)
        popen.return_value.poll.return_value = 0
        self.launcher.x11.games.return_value = []
        with (
            patch.dict(os.environ, DISPLAY=":test"),
            patch("shutil.which", return_value="flatpak"),
            patch("soberpro.launcher.subprocess.Popen") as hop,
        ):
            hop.return_value.poll.return_value = None
            self.s.browser.hop()
            self.assertEqual(hop.call_args.args[0][-2], join_url(101, OTHER))
            self.launcher.x11.games.return_value = [Mock(xid=9)]
            self.launcher.verify()
            self.s.monitor.instance = ["sober", "2", str(hop.return_value.pid)]
            self.s.observed((True, 1, Visit(101, OTHER)), "")
        self.assertIn("Potwierdzono serwer", self.s.banner.text())
        self.s.observed((True, 0, None), "")
        self.s.go(6)
        self.assertEqual(len(self.s.store.history()), 2)

    def test_exact_capacity_and_population_change(self):
        self.s.api.servers = Mock(return_value=([Server(JOB, 2, 53), Server(OTHER, 5, 53)], ""))
        self.s.browse(GAME)
        self.wait(self.s.work)
        b = self.s.browser
        b.picks[2].click()
        self.assertEqual(b.low.maximum(), 53)
        self.assertEqual([x.job for x in b.eligible()], [JOB])
        with patch.object(self.s, "play") as play:
            self.s.api.servers.return_value = ([Server(JOB, 3, 53)], "")
            b.random()
            self.wait(self.s.work)
            play.assert_not_called()
            self.assertIn("zmienił", b.detail.text())
        b.open(GAME)
        self.wait(self.s.work)
        self.assertEqual((b.filters().mode, b.filters().low), ("exact", 2))

    def test_occupancy_and_recent(self):
        self.assertEqual(filtered(ROWS, 0, set(), True), ROWS[::-1])
        self.assertEqual(filtered(ROWS, 1, set(), True), ROWS[:1])
        self.assertEqual(filtered(ROWS, 2, set(), False), ROWS[1:])
        self.assertEqual(filtered(ROWS, 0, {JOB}, True), ROWS[1:])

    def test_tracking_opt_out(self):
        self.cfg.tracking = False
        self.s.observed((True, 1, Visit(101, JOB)), "")
        self.assertEqual(self.s.store.history(), [])
        self.s.preferences.apply("tracking", True)
        self.s.start_clock -= 12
        self.s.observed((True, 0, None), "")
        r = self.s.store.history()[0]
        self.assertGreaterEqual(r["ended"] - r["started"], 12)

    def test_external_game_lookup_needs_consent(self):
        self.s.api.discover = Mock(return_value=[GAME])
        self.s.api.icons = Mock(return_value={})
        self.s.observed((True, 1, Visit(101, JOB)), "")
        self.s.api.discover.assert_not_called()
        self.assertEqual(self.s.current.title, "Place 101")
        self.s.preferences.apply("resolve_titles", True)
        self.wait(self.s.work)
        self.s.api.discover.assert_called_once_with("place:101")
        self.assertEqual(self.s.current.title, GAME.title)
        self.assertEqual(self.s.store.history()[0]["title"], GAME.title)

    def test_no_history_for_failed_or_untracked_launch(self):
        self.launcher.start = Mock()
        self.s.play(GAME, OTHER)
        self.s.launch_result(False)
        self.assertFalse(self.s.store.known(101))
        self.cfg.tracking = False
        self.s.play(GAME, OTHER)
        self.s.observed((True, 1, Visit(101, OTHER)), "")
        self.assertFalse(self.s.store.known(101))
        self.assertEqual(self.s.current.title, GAME.title)

    def test_server_timeout_and_rejoin(self):
        self.launcher.x11.games.return_value = []
        self.launcher.query = lambda args, fn: fn(
            0, "org.vinegarhq.Sober\tuser" if args[0] == "list" else ""
        )
        with (
            patch.dict(os.environ, DISPLAY=":test"),
            patch("shutil.which", return_value="flatpak"),
            patch("soberpro.launcher.subprocess.Popen") as child,
        ):
            child.return_value.poll.return_value = None
            self.s.play(GAME, JOB)
            self.launcher.x11.games.return_value = [Mock(xid=9)]
            self.launcher.verify()
            self.launcher.deadline = 0
            self.launcher.verify()
        self.launcher.start = Mock()
        self.assertIn("Brak potwierdzenia", self.s.banner.text())
        self.s.observed((True, 1, Visit(101, JOB)), "")
        self.s.observed((True, 0, None), "")
        self.s.api.servers = Mock(return_value=(ROWS, ""))
        self.s.browse(GAME)
        self.wait(self.s.work)
        self.s.browser.exclude.setChecked(True)
        self.assertEqual(self.s.browser.eligible(), ROWS[1:])
        self.launcher.start.reset_mock()
        self.s.browser.rejoin.click()
        self.launcher.start.assert_called_once_with(join_url(101, JOB), internal=True)

    def test_consent_initial_default_and_prompt(self):
        self.assertFalse(self.cfg.auto_switch)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            self.s.preferences.auto.click()
        self.assertFalse(self.launcher.automatic)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.s.preferences.auto.click()
        self.assertTrue(self.cfg.auto_switch and self.launcher.automatic)
        self.s.preferences.auto.click()
        self.launcher.x11.games.return_value = [Mock(xid=8)]
        self.launcher.query = lambda args, fn: fn(
            0, "org.vinegarhq.Sober\tuser" if args[0] == "list" else "org.vinegarhq.Sober\t5\t7\t8"
        )
        with patch.dict(os.environ, DISPLAY=":test"), patch("shutil.which", return_value="flatpak"):
            self.s.play(GAME, JOB)
            self.assertTrue(self.s.transfer.isVisible())
            prompt = self.w.findChild(QMessageBox)
            self.assertNotIn(JOB, prompt.informativeText())
            self.assertEqual(self.launcher.request.job, JOB)
            self.assertIn("Miejsce 101", prompt.informativeText())
            self.assertFalse(prompt.checkBox().isChecked())
            prompt.checkBox().setChecked(True)
            prompt.button(QMessageBox.StandardButton.Cancel).click()
        self.assertFalse(self.launcher.busy)
        self.launcher.x11.request_close.assert_not_called()
        self.assertFalse(self.cfg.auto_switch)
        with patch.dict(os.environ, DISPLAY=":test"), patch("shutil.which", return_value="flatpak"), patch.object(self.launcher, "switch") as switch:
            self.s.play(GAME, JOB)
            prompt = next(box for box in self.w.findChildren(QMessageBox) if box.isVisible())
            prompt.checkBox().setChecked(True)
            next(b for b in prompt.buttons() if prompt.buttonRole(b) == QMessageBox.ButtonRole.AcceptRole).click()
            self.assertTrue(self.cfg.auto_switch and self.launcher.automatic)
            switch.assert_called_once()
            self.launcher.cancel()

    def test_missing_discord(self):
        self.cfg.discord = True
        self.cfg.client_id = "12345678901234567"
        with patch("soberpro.presence.endpoint", return_value=None):
            self.s.rpc.sync(self.cfg, GAME, 2)
        self.assertIn("gniazda", self.s.preferences.feedback.text())

    def test_local_rpc_handshake(self):
        server = QLocalServer()
        path = str(self.path / "discord-ipc-0")
        if not server.listen(path):
            self.skipTest("local socket unavailable")
        self.addCleanup(server.close)
        self.cfg.discord = True
        self.cfg.client_id = "12345678901234567"
        with patch("soberpro.presence.endpoint", return_value=path):
            self.s.rpc.sync(self.cfg, GAME, 2)
        QTest.qWait(60)
        peer = server.nextPendingConnection()
        self.assertIsNotNone(peer)
        raw = bytes(peer.readAll())
        self.assertEqual(json.loads(raw[8:])["client_id"], self.cfg.client_id)

        def send(obj):
            body = json.dumps(obj).encode()
            peer.write(struct.pack("<II", 1, len(body)) + body)
            QTest.qWait(60)

        send({"evt": "READY"})
        msg = json.loads(bytes(peer.readAll())[8:])
        self.assertEqual(msg["args"]["activity"], {"details": "Roblox"})
        send({"cmd": "SET_ACTIVITY", "nonce": msg["nonce"]})
        self.assertIn("potwierdził", self.s.preferences.feedback.text())
        self.cfg.discord = False
        self.s.rpc.sync(self.cfg, GAME, 2)
        self.assertFalse(self.s.rpc.desired)

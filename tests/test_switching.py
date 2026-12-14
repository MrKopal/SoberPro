import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from soberpro.launcher import APP_ID, SessionManager, launch_arguments
from soberpro.roblox import join_url
from soberpro.switching import ExitWatch, Instance
from soberpro.tracking import Visit

PROCESS = subprocess.Popen
APP = QApplication.instance() or QApplication([])
JOB = "12345678-0012-3456-7890-123456789abc"
URL = join_url(101, JOB)
OLD = APP_ID + "\t1000\t1234\t1235"
NEW = APP_ID + "\t1001\t1236\t1237"


class SwitchingTests(unittest.TestCase):
    def setUp(self):
        for context in (
            patch.dict(os.environ, DISPLAY=":test"),
            patch("shutil.which", return_value="flatpak"),
        ):
            context.start()
            self.addCleanup(context.stop)
        self.x = Mock(alive=True, xwayland=True)
        self.x.games.return_value = [Mock(xid=70)]
        self.output = OLD
        self.backend = Mock(requires_restart=True)
        self.manager = SessionManager(self.x, backend=self.backend)
        self.manager.can_observe = True
        self.addCleanup(self.manager.cancel)
        self.manager.query = self.query
        self.prompt = Mock()
        self.manager.consent_requested.connect(self.prompt)
        self.messages = []
        self.manager.status.connect(self.messages.append)
        self.finished = []
        self.manager.finished.connect(self.finished.append)
        self.child = Mock()
        self.child.poll.return_value = None
        popen = patch("soberpro.launcher.subprocess.Popen", return_value=self.child)
        self.spawn = popen.start()
        self.addCleanup(popen.stop)

    def query(self, args, callback):
        callback(0, APP_ID + "\tuser" if args[0] == "list" else self.output)

    def empty(self):
        self.output = ""
        self.x.games.return_value = []

    def warm(self):
        self.manager.start(URL, internal=True)
        self.assertEqual(self.manager.phase, "consent")
        self.prompt.assert_called_once()
        self.manager.authorise(True)
        self.backend.begin.assert_called_once()
        request, instance, xid, ready, failed = self.backend.begin.call_args.args
        self.assertEqual(request.uri, URL)
        self.assertEqual(instance, Instance("1000", 1234, 1235))
        self.assertEqual(xid, 70)
        self.spawn.assert_not_called()
        return ready, failed

    def test_restart_exact_and_busy_through_log(self):
        ready, _ = self.warm()
        self.manager.start(join_url(77))
        self.empty()
        ready()
        self.assertEqual(self.spawn.call_args.args[0], ["flatpak", *launch_arguments(URL)])
        self.x.games.return_value = [Mock(xid=71)]
        self.manager.verify()
        self.manager.start(URL, internal=True)
        self.spawn.assert_called_once()
        self.assertTrue(self.manager.busy)
        self.assertEqual(self.finished, [])
        self.manager.observed(Visit(101, JOB))
        self.assertTrue(self.manager.busy)
        self.manager.observed(Visit(101, JOB), 1234)
        self.assertTrue(self.manager.busy)
        self.manager.observed(Visit(101, JOB), self.child.pid)
        self.assertEqual(self.finished, [True])
        self.assertEqual(len(self.manager.timing), 3)

    def test_no_log_observer_cannot_claim_join(self):
        self.empty()
        self.manager.can_observe = False
        self.manager.start(URL, internal=True)
        self.x.games.return_value = [Mock(xid=70)]
        self.manager.verify()
        self.assertEqual(self.finished, [False])

    def test_place_only_needs_real_connection(self):
        self.empty()
        self.manager.start(join_url(101), internal=True)
        self.x.games.return_value = [Mock(xid=70)]
        self.manager.verify()
        self.assertEqual(self.finished, [])
        self.manager.observed(Visit(101, JOB), self.child.pid)
        self.assertEqual(self.finished, [True])

    def test_cancel_start_cannot_spawn_while_flatpak_registers(self):
        self.empty()
        self.manager.start(URL, internal=True)
        self.manager.cancel()
        self.manager.start(URL, internal=True)
        self.spawn.assert_called_once()
        self.child.poll.return_value = 1
        self.manager.start(URL, internal=True)
        self.assertEqual(self.spawn.call_count, 2)

    def test_cold_launch_and_failed_child(self):
        self.empty()
        self.child.poll.return_value = 17
        self.child.returncode = 17
        self.manager.start(URL, internal=True)
        self.assertEqual(self.spawn.call_args.args[0], ["flatpak", *launch_arguments(URL)])
        self.backend.begin.assert_not_called()
        self.assertEqual(self.finished, [False])

    def test_spawn_exception_after_verified_exit(self):
        ready, _ = self.warm()
        self.empty()
        self.spawn.side_effect = OSError("no flatpak")
        ready()
        self.assertFalse(self.manager.busy)
        self.assertEqual(self.finished, [False])
        self.spawn.assert_called_once()

    def test_unavailable_job_then_retry_exact_target(self):
        self.empty()
        self.manager.start(URL, internal=True)
        self.x.games.return_value = [Mock(xid=70)]
        self.manager.verify()
        self.manager.deadline = 1
        self.manager.verify()
        self.assertEqual(self.finished, [False])
        self.child.poll.return_value = 0
        self.manager.reap()
        self.child.poll.return_value = None
        self.empty()
        self.manager.start(URL, internal=True)
        self.x.games.return_value = [Mock(xid=71)]
        self.manager.verify()
        self.manager.observed(Visit(101, JOB), self.child.pid)
        self.assertEqual(self.finished, [False, True])
        self.assertEqual([c.args[0] for c in self.spawn.call_args_list],
                         [["flatpak", *launch_arguments(URL)]] * 2)

    def test_other_job_cannot_succeed(self):
        self.empty()
        self.manager.start(URL, internal=True)
        self.x.games.return_value = [Mock(xid=70)]
        self.manager.verify()
        self.manager.observed(Visit(101, "22345678-0012-3456-7890-123456789abc"), self.child.pid)
        self.assertEqual(self.finished, [False])
        self.spawn.assert_called_once()

    def test_config_cannot_overlap_running_client(self):
        self.manager.start(config=True)
        self.assertEqual(self.finished, [False])
        self.spawn.assert_not_called()
        self.backend.begin.assert_not_called()

    def test_exit_zero_is_not_a_join(self):
        self.empty()
        self.child.poll.return_value = 0
        self.manager.start(URL)
        self.manager.deadline = 1
        self.manager.verify()
        self.assertEqual(self.finished, [False])

    def test_consent_rejected_no_action(self):
        self.manager.start(URL)
        self.manager.authorise(False)
        self.backend.begin.assert_not_called()
        self.spawn.assert_not_called()
        self.assertEqual(self.finished, [False])

    def test_auto_does_not_close_from_external_handler(self):
        self.manager.automatic = True
        self.manager.start(URL)
        self.prompt.assert_called_once()
        self.manager.cancel()
        self.manager.start(URL, internal=True)
        self.backend.begin.assert_called_once()
        self.spawn.assert_not_called()

    def test_instance_changed_during_prompt(self):
        self.manager.start(URL)
        self.output = NEW
        self.manager.authorise(True)
        self.backend.begin.assert_not_called()
        self.spawn.assert_not_called()

    def test_new_instance_during_shutdown(self):
        ready, _ = self.warm()
        self.output = NEW
        ready()
        self.assertEqual(self.finished, [False])
        self.spawn.assert_not_called()

    def test_cancel_stale_queries_and_exit(self):
        ready, _ = self.warm()
        self.manager.cancel()
        self.empty()
        self.manager.query = Mock()
        self.manager.start(URL)
        ready()
        callback = self.manager.query.call_args.args[1]
        self.manager.cancel()
        callback(0, APP_ID + "\tuser")
        self.manager.query.assert_called_once()
        self.spawn.assert_not_called()

    def test_timeout_and_failure_never_kill(self):
        ready, failed = self.warm()
        failed("Timeout")
        self.empty()
        ready()
        self.assertEqual(self.finished, [False])
        self.spawn.assert_not_called()
        self.child.kill.assert_not_called()

    def test_close_rejection_and_frozen_client(self):
        from soberpro.switching import RestartBackend

        manager = self.manager
        manager.backend = RestartBackend(self.x, manager)
        manager.automatic = True
        with patch("soberpro.switching.ExitWatch") as watch:
            self.x.request_close.return_value = False
            manager.start(URL, internal=True)
            self.assertEqual(self.finished, [False])
            self.x.request_close.return_value = True
            manager.start(URL, internal=True)
            self.assertTrue(manager.busy)
            manager.backend.expired()
            self.assertEqual(self.finished, [False, False])
            watch.return_value.close.assert_called()
        self.spawn.assert_not_called()

    def test_true_forwarding_backend_never_spawns(self):
        self.backend.requires_restart = False
        self.manager.start(URL)
        self.prompt.assert_not_called()
        self.backend.begin.call_args.args[3]()
        self.manager.observed(Visit(101, JOB))
        self.assertEqual(self.finished, [True])
        self.spawn.assert_not_called()

    def test_invalid_target_cannot_close_game(self):
        self.manager.automatic = True
        self.manager.start(URL + "&more", internal=True)
        self.assertEqual(self.finished, [False])
        self.spawn.assert_not_called()
        self.backend.begin.assert_not_called()

    def test_shared_lock(self):
        with tempfile.TemporaryDirectory() as d:
            first, second = [SessionManager(self.x, Path(d) / "session.lock") for _ in range(2)]
            first.query = Mock()
            second.query = Mock()
            first.start(URL)
            second.start(URL)
            second.query.assert_not_called()
            first.cancel()
            second.start(URL)
            second.query.assert_called_once()
            second.cancel()

    def test_waits_for_both_real_processes(self):
        args = [sys.executable, "-c", "import sys; sys.stdin.read()"]
        with (
            PROCESS(args, stdin=subprocess.PIPE) as one,
            PROCESS(args, stdin=subprocess.PIPE) as two,
        ):
            ready = Mock()
            watch = ExitWatch(Instance("1", one.pid, two.pid), ready, self.manager)
            try:
                one.stdin.close()
                one.wait(timeout=3)
                QTest.qWait(50)
                ready.assert_not_called()
                two.stdin.close()
                two.wait(timeout=3)
                QTest.qWait(50)
                ready.assert_called_once()
            finally:
                watch.close()


class GraphicsLaunchTests(unittest.TestCase):
    setUp = SwitchingTests.setUp
    empty = SwitchingTests.empty
    query = SwitchingTests.query
    warm = SwitchingTests.warm

    def prepare(self, result=0, race=False, lingering=False):
        from soberpro.settings import Settings
        from soberpro.gpu import Plan
        self.manager.gpu_settings = Settings()
        self.plan = Plan("Intel", ("DRI_PRIME=pci-0000_00_02_0!",), ("mesa", "renderD128", "intel"))
        for context in (patch("soberpro.gpu.detect"), patch("soberpro.gpu.preference", return_value=self.plan)):
            context.start()
            self.addCleanup(context.stop)

        def query(args, callback):
            if args[0] == "run":
                self.assertIn("--command=sh", args)
                self.assertIn("--env=" + self.plan.env[0], args)
                self.assertNotIn(URL, args)
                self.manager.probe_pid = 1234
                if lingering:
                    self.output = OLD
                if race:
                    self.output = NEW
                callback(result, "GPU_OK\n")
            else:
                self.query(args, callback)
        self.manager.query = query

    def check_spawn(self, url):
        self.spawn.assert_called_once()
        self.assertEqual(self.spawn.call_args.args[0], ["flatpak", *self.plan.arguments(launch_arguments(url))])

    def test_cold_gpu(self):
        self.prepare()
        self.empty()
        self.manager.start(URL, internal=True)
        self.check_spawn(URL)

    def test_normal_gpu(self):
        self.prepare()
        self.empty()
        self.manager.start()
        self.check_spawn("")

    def test_restart_gpu(self):
        self.prepare()
        ready, _ = self.warm()
        self.empty()
        ready()
        self.check_spawn(URL)

    def test_probe_failure(self):
        self.prepare(1)
        self.empty()
        self.manager.start(URL, internal=True)
        self.assertEqual(self.spawn.call_args.args[0], ["flatpak", *launch_arguments(URL)])
        self.assertFalse(self.manager.gpu_env)

    def test_probe_race(self):
        self.prepare(race=True)
        self.empty()
        self.manager.start(URL, internal=True)
        self.spawn.assert_not_called()
        self.assertFalse(self.manager.busy)

    def test_completed_probe_lingers_in_ps(self):
        for result in (0, 1):
            with self.subTest(result=result), patch("soberpro.launcher.QTimer.singleShot") as timer:
                self.prepare(result, lingering=True)
                self.empty()
                self.manager.start(URL, internal=True)
                self.assertTrue(self.manager.busy)
                self.manager.start(join_url(77), internal=True)
                self.spawn.assert_not_called()
                self.empty()
                timer.call_args.args[1]()
                args = launch_arguments(URL)
                self.spawn.assert_called_once()
                expected = self.plan.arguments(args) if not result else args
                self.assertEqual(self.spawn.call_args.args[0], ["flatpak", *expected])
                self.manager.cancel()
                self.child.poll.return_value = 0
                self.manager.reap()
                self.child.poll.return_value = None
                self.spawn.reset_mock()

    def test_probe_timeout_cancellation_and_foreign_instance(self):
        self.prepare(lingering=True)
        for action in ("cancel", "timeout", "replacement", "window"):
            with self.subTest(action=action), patch("soberpro.launcher.QTimer.singleShot") as timer:
                self.empty()
                self.manager.start(URL, internal=True)
                self.assertTrue(self.manager.busy)
                if action == "cancel":
                    self.manager.cancel()
                    self.empty()
                elif action == "timeout":
                    self.manager.deadline = 0
                elif action == "window":
                    self.x.games.return_value = [Mock(xid=42)]
                else:
                    self.output = NEW
                timer.call_args.args[1]()
                self.spawn.assert_not_called()
                self.assertFalse(self.manager.busy)

    def test_unchanged_owned_gpu_plan_does_not_probe_again_on_restart(self):
        self.prepare()
        self.manager.gpu_pid = 1234
        self.manager.last_plan = self.plan
        ready, _ = self.warm()
        self.empty()
        with patch("soberpro.gpu.probe_arguments") as probe:
            ready()
            probe.assert_not_called()
        self.check_spawn(URL)

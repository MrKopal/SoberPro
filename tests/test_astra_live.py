from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication

from astra_live.events import Feed, PROJECT, Session, discover, local_png
from astra_live.__main__ import Viewer
from astra_live.report import report

APP = QApplication.instance() or QApplication([])


def line(kind, **payload):
    return (json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(),
                            type=kind, payload=payload)) + "\n").encode()


def header(cwd=PROJECT, model="gpt-6.3-astra", **kwargs):
    return (line("session_meta", cwd=str(cwd), id="sample", **kwargs)
            + line("turn_context", model=model))


def item(kind, **data):
    return line("event_msg", type="item_completed", item=dict(type=kind, **data))


def message(text):
    return item("AgentMessage", phase="commentary", content=[dict(type="Text", text=text)])


class ViewerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "sessions/2026/12/13/rollout-sample.jsonl"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(header())
        self.feed = Feed(self.path)

    def append(self, data):
        with self.path.open("ab") as stream:
            stream.write(data)

    def test_scoped_discovery(self):
        for i, data in enumerate((header(self.root), header(model="other"),
                                  header(parent_thread_id="agent"), b'{bad}\n')):
            self.path.with_name(f"rollout-{i}.jsonl").write_bytes(data)
        (self.root / "session_index.jsonl").write_text('{"id":"sample","thread_name":"SoberSuite"}\n')
        self.assertEqual([(s.name, s.path) for s in discover(self.root)], [("SoberSuite", self.path)])

    def test_live_append_including_partial_json_and_broken_record(self):
        data = message("Gotowe")
        self.append(b"invalid\n" + data[:-2])
        self.feed.poll()
        self.assertEqual(len(self.feed.events), 0)
        self.append(data[-2:])
        self.assertTrue(self.feed.poll())
        self.assertFalse(self.feed.poll())
        self.assertEqual([e.note for e in self.feed.events], ["Gotowe"])
        self.path.write_bytes(header() + message("Nowy"))
        self.feed.poll()
        self.assertEqual([e.note for e in self.feed.events], ["Nowy"])

    def test_replacement_is_checked(self):
        self.feed.poll()
        replacement = self.root / "other.jsonl"
        replacement.write_bytes(header(self.root) + message("unrelated"))
        replacement.replace(self.path)
        with self.assertRaises(PermissionError):
            self.feed.poll()
        self.assertFalse(self.feed.events)

    def test_allowlist_and_model_change(self):
        self.append(item("UserMessage", content="secret") + item("Reasoning", raw_content="secret")
                    + item("AgentMessage", phase="internal", content=[dict(type="Text", text="secret")])
                    + item("CommandExecution", command=["bash", "-lc", "git status --secret"],
                           aggregated_output="secret", status="failed", exit_code=1,
                           duration=dict(secs=1, nanos=500000000))
                    + line("turn_context", model="other") + message("secret"))
        self.feed.poll()
        self.assertEqual(len(self.feed.events), 1)
        event = self.feed.events[0]
        self.assertTrue(event.failed)
        self.assertEqual((event.title, event.duration), ("git", 1.5))
        self.assertNotIn("secret", repr(event))

    def test_multiple_file_targets_and_heredoc(self):
        self.append(item("CommandExecution", command=["bash", "-lc",
                    "cat > a.py <<'PY'\ncat > secret.py\nPY\ncat > b.py <<'PY'\nPY"]))
        self.feed.poll()
        self.assertEqual(self.feed.events[0].files, ("a.py", "b.py"))

    def test_preview_scope(self):
        folder = self.root / "project"
        folder.mkdir()
        image = folder / "image.png"
        image.touch()
        outside = self.root / "outside.png"
        outside.touch()
        link = folder / "link.png"
        link.symlink_to(outside)
        self.assertEqual(local_png(image.as_uri(), folder), image)
        self.assertIsNone(local_png(link.as_uri(), folder))
        self.assertIsNone(local_png(outside.as_uri(), folder))
        self.assertIsNone(local_png("https://example.org/a.png", folder))

    def test_pause_resume_filter_and_switch(self):
        self.append(message("<b>Astra</b>"))
        other = self.root / "other.jsonl"
        other.write_bytes(header() + message("Drugi"))
        sessions = [Session(self.path, "First", "1", 1), Session(other, "Second", "2", 0)]
        with patch("astra_live.__main__.discover", return_value=sessions):
            view = Viewer()
        self.addCleanup(view.close)
        view.show()
        APP.processEvents()
        self.assertTrue(view.dashboard.isVisible())
        self.assertFalse(view.list.isVisible())
        self.assertEqual(view.note.toPlainText(), "<b>Astra</b>")
        view.pause.click()
        self.assertFalse(view.timer.isActive())
        self.append(item("CommandExecution", command=["cat README.md"], exit_code=1))
        self.assertEqual(view.list.count(), 1)
        view.pause.click()
        self.assertTrue(view.timer.isActive())
        self.assertEqual(view.list.count(), 2)
        self.assertIn("instrukcję", view.headline.text())
        self.assertIn("nie powiodła", view.context.text())
        view.more.click()
        self.assertTrue(view.list.isVisible())
        view.filters.setCurrentText("Błędy")
        self.assertEqual(view.list.count(), 1)
        view.list.setCurrentRow(0)
        self.assertIn("Kod wyjścia 1", view.note.toPlainText())
        view.back.click()
        self.assertEqual(view.note.toPlainText(), "<b>Astra</b>")
        view.search.setText("missing")
        self.assertEqual(view.list.count(), 0)
        view.sessions.setCurrentIndex(1)
        self.assertEqual(view.note.toPlainText(), "Drugi")
        self.assertEqual(view.list.count(), 1)
        self.assertEqual(sum(map(len, view.chart.bins)), 1)

    def test_test_result_overrides_shell_success_and_skips_are_separate(self):
        self.append(item("CommandExecution", command=["python -m unittest | tail"], exit_code=0,
                         aggregated_output="Ran 10 tests in 0.1s\n\nFAILED (failures=1)\n"))
        self.feed.poll()
        self.assertTrue(report(self.feed.events).warning)
        self.append(item("CommandExecution", command=["python -m unittest"], exit_code=0,
                         aggregated_output="Ran 12 tests in 0.1s\n\nOK (skipped=2)\n"))
        self.feed.poll()
        data = report(self.feed.events)
        self.assertFalse(data.warning)
        self.assertIn("10 z 12", data.checks)
        self.assertIn("Pominięto 2", data.checks)
        self.assertIn("Wykryto problem", data.history[1][1])

    def test_report_indicates_changes_after_tests(self):
        self.append(item("CommandExecution", command=["python -m unittest"], exit_code=0,
                         aggregated_output="Ran 2 tests in 1.0s\n\nOK\n"))
        self.append(item("CommandExecution", command=[
            "python3 - <<'PY'\np = Path('sobercrosshair/settings.py')\np.write_text(s)\nPY"]))
        self.feed.poll()
        data = report(self.feed.events)
        self.assertIn("ustawień", data.title)
        self.assertIn("Późniejsze zmiany", data.checks)
        self.assertNotIn("write_text", repr(data))

    def test_report_does_not_infer_completion_from_plans(self):
        self.append(message("I'll check the installer and run the tests."))
        self.feed.poll()
        data = report(self.feed.events)
        self.assertNotIn("udała", data.title)
        self.assertIn("instalacji", data.title)
        self.assertFalse(data.warning)

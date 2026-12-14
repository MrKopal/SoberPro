import json
import threading
from concurrent.futures import ThreadPoolExecutor
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from soberpro.analytics import calendar_bins
from soberpro.database import Library, LocalStore
from soberpro.launcher import APP_ID, launch_arguments
from soberpro.presence import activity
from soberpro.roblox import ApiError, Client, Game, join_url, lookup
from soberpro.settings import Settings, load, save
from soberpro.sober import Control, Monitor, instances
from soberpro.tracking import LogReader, Visit

JOB = "12345678-0012-3456-7890-123456789abc"
GAME = Game(101, 202, "Example", image="https://tr.rbxcdn.com/icon.png")
DETAILS = b'{"data":[{"id":202,"rootPlaceId":101,"name":"Example","playing":12,"visits":54}]}'


class ServiceTests(unittest.TestCase):
    def test_search_and_cache(self):
        fetch = Mock(
            side_effect=[
                b'{"searchResults":[{"contentGroupType":"Game","contents":[{"universeId":202}]}]}',
                DETAILS,
            ]
        )
        client = Client(fetch)
        games = client.discover("Space & time")
        self.assertIn("searchQuery=Space+%26+time", fetch.call_args_list[0].args[0])
        self.assertEqual((games[0].place, games[0].playing, games[0].visits), (101, 12, 54))
        self.assertEqual(client.discover("Space & time"), games)
        self.assertEqual(fetch.call_count, 2)

    def test_place_universe_and_subplace(self):
        c = Client(Mock(side_effect=[b'{"universeId":202}', DETAILS, b'{"universeId":null}']))
        self.assertEqual(
            c.discover("https://www.roblox.com/pl/games/303/Title?foo=9")[0].place, 303
        )
        self.assertEqual(c.discover("202")[0].place, 101)
        self.assertEqual(c.discover("universe:202")[0].place, 101)
        self.assertEqual(lookup("https://www.roblox.com/games/start?placeId=123"), ("place", 123))

    def test_do_not_send_untrusted_urls(self):
        fetch = Mock()
        c = Client(fetch)
        for text in (
            "https://roblox.com.bad/games/1",
            "roblox-player:ticket",
            "file:///tmp/foo",
            "https://roblox.com@bad.test/games/2",
            "https://www.roblox.com/share?code=x",
        ):
            with self.assertRaises(ValueError):
                c.discover(text)
        for url in ("http://tr.rbxcdn.com/x", "https://tr.rbxcdn.com@evil.org/test"):
            with self.assertRaises(ApiError):
                c.image(url)
        fetch.assert_not_called()

    def test_api_errors_and_offline(self):
        sleep = Mock()
        c = Client(Mock(side_effect=TimeoutError), sleep)
        with self.assertRaises(ApiError):
            c.discover("game")
        self.assertEqual(sleep.call_count, 2)
        for call, base in zip(sleep.call_args_list, [0.5, 1]):
            self.assertTrue(base <= call.args[0] <= base + 0.2)
        for raw in (b"{", b"[]", b"{}"):
            with self.assertRaises(ApiError):
                Client(lambda _, raw=raw: raw).discover("game")

    def test_shared_page_and_budget(self):
        entered, release = threading.Event(), threading.Event()

        def page(url):
            entered.set()
            self.assertTrue(release.wait(2))
            return b'{"data":[]}'

        fetch = Mock(side_effect=page)
        c = Client(fetch)
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(c.servers, 101)
            self.assertTrue(entered.wait(2))
            second = pool.submit(c.servers, 101)
            release.set()
            self.assertEqual(first.result(), second.result())
        c.servers(101)
        fetch.assert_called_once()
        c.servers(101, fresh=True)
        c.servers(101, cursor="page")
        with self.assertRaisesRegex(ApiError, "Limit"):
            c.servers(101, cursor="third")
        with self.assertRaisesRegex(ApiError, "Anulowano"):
            c.servers(101, stop=release)
        self.assertEqual(fetch.call_count, 3)

    def test_preflight_observes_http_cooldown_even_with_cached_page(self):
        fetch = Mock(side_effect=[
            b'{"data":[]}', HTTPError("", 429, "", {"Retry-After": "30"}, None)
        ])
        client = Client(fetch)
        client.servers(101)
        with self.assertRaisesRegex(ApiError, "Limit"):
            client.servers(101, fresh=True)
        self.assertGreater(client.server_wait(), 0)
        with self.assertRaisesRegex(ApiError, "Limit"):
            client.servers(101, fresh=True, preflight=True)
        self.assertEqual(fetch.call_count, 2)

    def test_rate_limit(self):
        fetch = Mock(side_effect=HTTPError("", 429, "", {"Retry-After": "30"}, None))
        c = Client(fetch)
        for text in ("one", "two"):
            with self.assertRaisesRegex(ApiError, "Limit"):
                c.discover(text)
        fetch.assert_called_once()

    def test_server_paging_and_filter_bad_data(self):
        server = {
            "id": JOB,
            "playing": 2,
            "maxPlayers": 12,
            "ping": 21,
            "playerTokens": ["ignored"],
        }
        fetch = Mock(
            return_value=json.dumps(
                {
                    "nextPageCursor": "next",
                    "data": [server, dict(server, playing=13), dict(server, id="bad"), {}],
                }
            ).encode()
        )
        rows, cursor = Client(fetch).servers(101, True, "a&b")
        self.assertIn("cursor=a%26b", fetch.call_args.args[0])
        self.assertIn("sortOrder=Desc", fetch.call_args.args[0])
        self.assertEqual(cursor, "next")
        self.assertEqual([s.job for s in rows], [JOB])
        self.assertFalse(hasattr(rows[0], "ping"))

    def test_exact_instance_never_downgrades(self):
        uri = f"roblox://experiences/start?placeId=101&gameInstanceId={JOB}"
        self.assertEqual(launch_arguments(join_url(101, JOB))[-3:], ["@@u", uri, "@@"])
        for bad in ("", "00000000-0000-0000-0000-000000000000", JOB + "&foo=bar", 42):
            with self.assertRaises(ValueError):
                join_url(101, bad)

    def test_discord_privacy(self):
        s = Settings()
        self.assertFalse(s.discord)
        self.assertEqual(activity(s, GAME, 42), {"details": "Roblox"})
        s.share_art = True
        self.assertNotIn("assets", activity(s, GAME, 42))
        s.share_time = s.share_title = True
        payload = activity(s, GAME, 42)
        self.assertEqual(payload["assets"]["large_image"], GAME.image)
        self.assertEqual(payload["timestamps"]["start"], 42)
        self.assertEqual(payload["details"], GAME.title)


class DiskTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.path = self.root / "library.sqlite3"

    def test_v2_upgrade(self):
        self.path.write_text(
            json.dumps(
                {
                    "version": 2,
                    "theme": "amber",
                    "image": "a.png",
                    "favorites": ["Cross"],
                    "shortcut": "Ctrl+F8",
                    "auto_hide": True,
                    "preset": "PNG",
                }
            )
        )
        settings = load(self.path)
        self.assertFalse(settings.discord)
        settings.share_time = True
        save(settings, self.path)
        result = load(self.path)
        self.assertEqual(result, settings)
        self.assertEqual(
            (result.image, result.theme, result.shortcut), ("a.png", "amber", "Ctrl+F8")
        )

    def test_migration_persistence_and_analytics(self):
        store = Library(self.path)
        self.assertEqual(store.db.execute("PRAGMA user_version").fetchone()[0], 1)
        store.remember(GAME)
        store.favourite(101, True)
        store.remember(GAME)
        store.heartbeat(store.begin(101, JOB, 100), 200)
        store.heartbeat(store.begin(303, JOB, 220, 202), 320)
        store.db.close()
        store = Library(self.path)
        self.addCleanup(store.db.close)
        self.assertEqual(store.favourites()[0]["place"], 101)
        self.assertEqual(store.history()[0]["place"], 303)
        self.assertEqual(store.visited(101, 160), {JOB})
        self.assertFalse(store.visited(101, 210))
        self.assertEqual(store.last_server(303)["job"], JOB)
        self.assertEqual(store.periods([0, 130, 300, 330]), [30, 150, 20])
        stats = store.stats()
        self.assertEqual(len(stats), 1)
        self.assertEqual(tuple(stats[0]), ("Example", 200, 2, 100, 320))

    def test_future_database_preserved(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA user_version=9")
        db.close()
        warn = Mock()
        store = LocalStore(warn, self.path)
        warn.assert_called_once()
        self.assertFalse(store.available)
        self.assertEqual(store.history(), [])
        self.assertEqual(store.periods([0, 10]), [0])
        with self.assertRaises(sqlite3.DatabaseError):
            Library(self.path)

    def test_calendar_boundaries(self):
        for mode, count in enumerate([7, 8, 12]):
            labels, periods = calendar_bins(mode, date(2026, 1, 1))
            self.assertEqual(len(labels), count)
            self.assertEqual(len(periods), count + 1)
            self.assertEqual(sorted(periods), periods)
        self.assertEqual(labels[-2:], ["12/25", "01/26"])

    def test_log_partial_lines_rotation_and_failure(self):
        reader = LogReader()
        f = self.root / "sober.log"
        join = f"info: Roblox: 2026-01-01T10:00:00.123Z,0 [FLog::Output] ! Joining game '{JOB}' place 101 at "
        f.write_text(join + "\n[FLog::GameJoinLoadTime] universeid:202\n[FLog::Network] Replicator")
        self.assertIsNone(reader.poll(self.root, 1))
        with f.open("a") as out:
            out.write(" created for player\n")
        self.assertEqual(reader.poll(self.root, 1), Visit(101, JOB, 202))
        self.assertIsNone(LogReader().poll(self.root, 2_000_000_000))
        with f.open("a") as out:
            out.write("[FLog::SingleSurfaceApp] leaveUGCGameInternal\n")
        self.assertIsNone(reader.poll(self.root, 1))
        f.write_text(join + "\n[DFLog::NetworkClient] Client:Disconnect\n")
        self.assertIsNone(reader.poll(self.root, 1))

    @patch("soberpro.sober.query")
    def test_monitor_ambiguous_instances(self, query):
        line = f"{APP_ID}\t123\t{os.getpid()}\n"
        query.side_effect = [line * 2, APP_ID + "\n", line, ""]
        monitor = Monitor(self.root)
        self.assertEqual(monitor.poll(), (True, 2, None))
        self.assertEqual(monitor.poll(), (True, 1, None))
        self.assertEqual(instances(), [])

    @patch("soberpro.sober.query")
    def test_monitor_ignores_exited_probe_and_incomplete_pid(self, query):
        line = f"{APP_ID}\t123\t{os.getpid()}\n"
        query.side_effect = [line, APP_ID + "\n", f"{APP_ID}\t124\t", line]
        monitor = Monitor(self.root)
        with patch("soberpro.sober.start_time", side_effect=FileNotFoundError):
            self.assertEqual(monitor.poll(), (True, 1, None))
            self.assertIsNone(monitor.instance)
        self.assertEqual(monitor.poll(), (True, 1, None))
        self.assertIsNone(monitor.instance)
        self.assertEqual(monitor.poll(), (True, 1, None))
        self.assertEqual(monitor.instance[2], str(os.getpid()))

    @patch("soberpro.sober.instances")
    def test_safe_restore(self, instances):
        control = Control(self.root, self.root / "backups")
        control.file.parent.mkdir(parents=True)
        old = b'// caution\n{"enable_hidpi": true, "unknown": 2}'
        control.file.write_bytes(old)
        self.assertEqual(control.inspect(), {"enable_hidpi": True})
        copy = control.backup()
        control.file.write_text("{}")
        instances.return_value = [1]
        with self.assertRaises(RuntimeError):
            control.restore(copy)
        self.assertEqual(control.file.read_text(), "{}")
        instances.return_value = []
        control.restore(copy)
        self.assertEqual(control.file.read_bytes(), old)
        self.assertEqual(len(list(control.backups.iterdir())), 2)
        link = control.backups / "sober-symlink.json"
        link.symlink_to(copy)
        with self.assertRaises(OSError):
            control.restore(link)
        copy.write_text("invalid")
        with self.assertRaises(ValueError):
            control.restore(copy)
        self.assertEqual(control.file.read_bytes(), old)

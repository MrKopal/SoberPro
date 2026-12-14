import json
import threading
import unittest
from unittest.mock import Mock
from uuid import UUID

from soberpro.roblox import ApiError, Client, Server
from soberpro.servers import Discovery, Filters, Scan, choose


def server(i, count, capacity=32):
    return Server(str(UUID(int=i)), count, capacity)


class Queue:
    def __init__(self):
        self.items = []

    def submit(self, work, done):
        self.items.append((work, done))

    def advance(self):
        work, done = self.items.pop(0)
        try:
            done(work(), "")
        except ApiError as exc:
            done(None, str(exc))


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.rows = [server(i + 1, i) for i in range(33)]
        self.api = Mock()
        self.q = Queue()
        self.service = Discovery(self.api)
        self.scan = Scan(self.service, self.q, Mock())

    def test_numeric_modes(self):
        for mode, expected in (
            ("exact", [2]),
            ("range", list(range(2, 6))),
            ("min", list(range(2, 32))),
            ("max", [0, 1, 2]),
            ("empty", [0]),
            ("low", [0, 1, 2]),
            ("high", list(range(24, 32))),
        ):
            with self.subTest(mode=mode):
                rows = Filters(mode, 2, 5).matching(self.rows)
                self.assertEqual([r.playing for r in rows], expected)
        self.assertEqual(Filters("exact", 0).matching(self.rows), self.rows[:1])
        self.assertEqual(Filters("exact", 32, full=False).matching(self.rows), self.rows[-1:])
        self.assertEqual(Filters("exact", 2).matching(self.rows[1:4]), [self.rows[2]])

    def test_hop_avoids_current_recent_and_full(self):
        self.assertIsNone(choose([self.rows[1], self.rows[-1]], self.rows[1].job, set()))
        self.assertEqual(choose(self.rows[:3], self.rows[0].job, {self.rows[1].job}), self.rows[2])
        self.assertEqual(choose(self.rows, None, set(), "most"), self.rows[-2])
        self.assertEqual(choose(self.rows, None, set(), "fewest"), self.rows[0])
        f = Filters(current=True, recent=True, descending=True)
        self.assertEqual(
            f.matching(self.rows[:4], self.rows[1].job, {self.rows[0].job}), self.rows[2:4][::-1]
        )

    def test_cursors_dedup_empty_page_and_later_match(self):
        self.api.servers.side_effect = [(self.rows[:2], "abc&"), ([], "b"), (self.rows[1:4], "")]
        f = Filters("exact", 2)
        self.scan.start(12, f)
        self.q.advance()
        self.assertEqual(self.scan.state, "paused")
        self.scan.more()
        self.assertFalse(f.matching(self.scan.rows.values()))
        self.q.advance()
        self.scan.more()
        self.q.advance()
        self.assertEqual(len(self.scan.rows), 4)
        self.assertEqual(f.matching(self.scan.rows.values()), [self.rows[2]])
        self.assertEqual(self.scan.state, "done")

    def test_bounded_scan_resume_loop(self):
        self.api.servers.side_effect = [([], str(i)) for i in range(1, 3)] + [([], "2")]
        self.scan.start(12, Filters())
        self.q.advance()
        self.scan.more()
        self.scan.more()
        self.assertEqual(len(self.q.items), 1)
        self.q.advance()
        self.assertEqual(self.scan.state, "paused")
        self.assertFalse(self.q.items)
        self.scan.more()
        self.q.advance()
        self.assertEqual(self.scan.state, "limit")

    def test_cancel_drops_worker_and_superseded_callback(self):
        self.api.servers.return_value = (self.rows, "next")
        self.scan.start(12, Filters())
        work, done = self.q.items.pop()
        page = work()
        self.scan.cancel()
        done(page, "")
        self.assertFalse(self.scan.rows)
        self.assertEqual(self.scan.state, "cancelled")
        self.scan.start(13, Filters())
        self.scan.start(14, Filters())
        self.q.advance()
        self.assertFalse(self.scan.rows)

    def test_errors_and_cooldown(self):
        for message, state in [("Limit zapytań Roblox.", "rate"), ("Brak sieci", "error")]:
            self.api.servers.side_effect = ApiError(message)
            self.scan.start(12, Filters())
            self.q.advance()
            self.assertEqual(self.scan.state, state)
            self.assertFalse(self.q.items)

    def test_cache_and_refresh_before_join(self):
        fetch = Mock(side_effect=[
            json.dumps({"data": [{"id": server(1, n).job, "playing": n, "maxPlayers": 32}]}).encode()
            for n in (2, 3)
        ])
        self.service.api = Client(fetch)
        for _ in range(2):
            self.scan.start(12, Filters())
            self.q.advance()
        self.assertEqual(fetch.call_count, 1)
        ready = Mock()
        self.scan.verify(server(1, 2).job, ready)
        self.scan.verify(server(1, 2).job, ready)
        self.q.advance()
        ready.assert_called_once_with(server(1, 3))
        self.assertFalse(self.q.items)

    def test_no_private_or_missing_friend_target(self):
        self.api.servers.return_value = (self.rows, "")
        with self.assertRaises(ApiError):
            self.service.public_target(15, server(100, 2).job, threading.Event())

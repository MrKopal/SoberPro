"""Public server queries, bounded cursor scans and exact occupancy matching."""

from collections import OrderedDict
from dataclasses import dataclass
import random
import threading
import time

from .roblox import ApiError

MODES = {
    "all": "Wszystkie",
    "exact": "Dokładnie",
    "min": "Minimum",
    "max": "Maksimum",
    "range": "Zakres",
    "empty": "Puste",
    "low": "Prawie puste",
    "high": "Prawie pełne",
}


@dataclass(frozen=True)
class Filters:
    mode: str = "all"
    low: int = 0
    high: int = 0
    full: bool = True
    current: bool = False
    recent: bool = False
    descending: bool = False

    @classmethod
    def load(cls, data):
        defaults = vars(cls())
        values = {
            k: v for k, v in (data or {}).items() if k in defaults and type(v) is type(defaults[k])
        }
        if values.get("mode") not in MODES:
            values.pop("mode", None)
        for key in ("low", "high"):
            if key in values and not 0 <= values[key] <= 100000:
                values.pop(key)
        return cls(**values)

    def accepts(self, row, active=None, visited=()):
        count, cap = row.playing, row.capacity
        if (
            (self.full and count >= cap)
            or (self.current and row.job == active)
            or (self.recent and row.job in visited)
        ):
            return False
        return {
            "all": True,
            "exact": count == self.low,
            "min": count >= self.low,
            "max": count <= self.low,
            "range": self.low <= count <= self.high,
            "empty": count == 0,
            "low": count <= 2,
            "high": 4 * count >= 3 * cap,
        }[self.mode]

    def matching(self, rows, active=None, visited=()):
        return sorted(
            (s for s in rows if self.accepts(s, active, visited)),
            key=lambda s: s.playing,
            reverse=self.descending,
        )


def choose(rows, active, visited, strategy="random"):
    pool = [s for s in rows if s.job != active and s.playing < s.capacity]
    if not pool:
        return None
    if strategy in ("fewest", "most"):
        count = (min if strategy == "fewest" else max)(s.playing for s in pool)
        pool = [s for s in pool if s.playing == count]
    return random.choice([s for s in pool if s.job not in visited] or pool)


class Discovery:
    """Shared short-lived cache. A preflight always bypasses the cache."""

    def __init__(self, api):
        self.api = api
        self.cache = OrderedDict()
        self.lock = threading.Lock()

    def page(self, place, descending, cursor, full, stop, fresh=False):
        if stop.is_set():
            raise ApiError("Anulowano.")
        key = place, descending, cursor, full
        with self.lock:
            stamp, page = self.cache.get(key, (0, None))
            if not fresh and page and time.monotonic() - stamp < 20:
                return page
        result = self.api.servers(place, descending, cursor, hide_full=full, stop=stop)
        if not stop.is_set():
            with self.lock:
                self.cache[key] = time.monotonic(), result
                self.cache.move_to_end(key)
                while len(self.cache) > 24:
                    self.cache.popitem(last=False)
        return result

    def public_target(self, place, job, stop):
        """Only accept an exact, public, non-full friend destination."""
        cursor = ""
        for _ in range(Scan.BATCH):
            rows, cursor = self.page(place, False, cursor, True, stop, True)
            for row in rows:
                if job == row.job and row.playing < row.capacity:
                    return row
            if not cursor:
                break
        raise ApiError(
            "Nie potwierdzono wolnego miejsca na tym publicznym serwerze. Nie dołączono."
        )


class Scan:
    """One generation per scan. Only the Qt thread consumes and advances cursors."""

    # Production endpoint advertised 3 requests per 60 seconds. Reserve a join check.
    BATCH = 2
    LIMIT = 30

    def __init__(self, service, workers, changed):
        self.service, self.workers, self.changed = service, workers, changed
        self.stop = threading.Event()
        self.rows, self.sources = {}, {}
        self.pages = set()
        self.cursor = ""
        self.state = "idle"
        self.error = ""

    def start(self, place, filters, fresh=False):
        self.stop.set()
        self.stop = threading.Event()
        self.place, self.desc, self.full = place, filters.descending, filters.full
        self.rows.clear()
        self.sources.clear()
        self.pages.clear()
        self.cursor = ""
        self.more(fresh)

    def cancel(self):
        self.stop.set()
        if self.state in ("search", "checking"):
            self.state = "cancelled"
            self.changed()

    def more(self, fresh=False):
        self.stop.set()
        self.stop = threading.Event()
        self.error = ""
        self.state = "search"
        self.changed()
        self.fetch(self.BATCH, fresh)

    def submit(self, cursor, fresh, callback):
        stop = self.stop
        params = self.place, self.desc, cursor, self.full, stop, fresh

        def done(page, error):
            if stop.is_set() or stop is not self.stop:
                return
            if error or not page:
                self.error = error or "Błąd odczytu strony."
                self.state = "rate" if "Limit zapytań" in self.error else "error"
                self.changed()
                return
            callback(*page)

        self.workers.submit(lambda: self.service.page(*params), done)

    def fetch(self, remaining, fresh):
        cursor = self.cursor

        def received(rows, token):
            self.pages.add(cursor)
            for row in rows:
                self.rows[row.job] = row
                self.sources[row.job] = cursor
            self.cursor = token
            if not token:
                self.state = "done"
            elif token in self.pages or len(self.pages) >= self.LIMIT:
                self.state, self.cursor = "limit", ""
            elif remaining == 1:
                self.state = "paused"
            self.changed()
            if self.state == "search" and not self.stop.is_set():
                self.fetch(remaining - 1, fresh)

        self.submit(cursor, fresh, received)

    def verify(self, job, ready):
        if self.state == "checking" or job not in self.sources:
            return
        self.stop.set()
        self.stop = threading.Event()
        previous = self.state
        self.state = "checking"
        self.changed()
        source = self.sources[job]

        def checked(rows, _token):
            self.state = "paused" if previous == "search" and self.cursor else previous
            self.rows.pop(job, None)
            for row in rows:
                self.rows[row.job] = row
                self.sources[row.job] = source
            self.changed()
            ready(self.rows.get(job))

        self.submit(source, True, checked)

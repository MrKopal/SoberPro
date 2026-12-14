"""Public server queries, bounded cursor scans and exact occupancy matching."""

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
    """Shared short-lived cache. Prefer new data for preflight when the request budget permits."""

    def __init__(self, api):
        self.api = api

    def page(self, place, descending, cursor, full, stop, fresh=False, *, preflight=False):
        if stop.is_set():
            raise ApiError("Anulowano.")
        return self.api.servers(
            place, descending, cursor, hide_full=full, stop=stop, fresh=fresh,
            preflight=preflight,
        )

    def public_target(self, place, job, stop):
        """Only accept an exact, public, non-full friend destination."""
        cursor = ""
        seen = set()
        for _ in range(3):
            seen.add(cursor)
            rows, cursor = self.page(place, False, cursor, True, stop, True)
            for row in rows:
                if job == row.job and row.playing < row.capacity:
                    return row
            if not cursor or cursor in seen:
                break
        raise ApiError(
            "Nie potwierdzono wolnego miejsca na tym publicznym serwerze. Nie dołączono."
        )


class Scan:
    """One generation per scan. Only the Qt thread consumes and advances cursors."""

    # Fetch one page per user action, even when a filter has no matches.
    LIMIT = 30

    def __init__(self, service, workers, changed, defer=None):
        self.defer = defer
        self.service, self.workers, self.changed = service, workers, changed
        self.stop = threading.Event()
        self.rows, self.sources, self.loaded = {}, {}, {}
        self.pages = set()
        self.cursor = ""
        self.state = "idle"
        self.error = ""

    def start(self, place, filters, fresh=False):
        self.stop.set()
        # Keep a usable snapshot until a manual reload of the same query succeeds.
        query = (place, filters.descending, filters.full)
        replace = bool(fresh and self.pages and query == (self.place, self.desc, self.full))
        self.place, self.desc, self.full = query
        if not replace:
            self.clear()
        self.state = "idle"
        self.more(fresh, replace=replace)

    def clear(self):
        self.rows.clear()
        self.sources.clear()
        self.loaded.clear()
        self.pages.clear()
        self.cursor = ""

    def cancel(self):
        self.stop.set()
        if self.state in ("search", "checking"):
            self.state = "cancelled"
            self.changed()

    def more(self, fresh=False, *, replace=False, advance=None):
        if self.state in ("search", "checking", "done", "limit"):
            return
        self.stop.set()
        self.stop = threading.Event()
        self.error = ""
        self.state = "search"
        self.changed()
        self.fetch(fresh, replace, advance)

    def submit(self, cursor, fresh, callback, *, preflight=False, retry=True):
        stop = self.stop
        params = self.place, self.desc, cursor, self.full, stop, fresh

        def done(page, error):
            if stop.is_set() or stop is not self.stop:
                return
            if error or not page:
                if retry and self.defer and error and error.startswith("Limit "):
                    def resume():
                        if not stop.is_set() and stop is self.stop:
                            self.submit(cursor, fresh, callback, preflight=preflight, retry=False)
                    if self.defer(resume):
                        return
                self.error = error or "Błąd odczytu strony."
                self.state = "rate" if "Limit " in self.error else "error"
                self.changed()
                return
            callback(*page)

        self.workers.submit(lambda: self.service.page(*params, preflight=preflight), done)

    def fetch(self, fresh, replace, advance):
        cursor = "" if replace else self.cursor

        def received(rows, token):
            if replace:
                self.clear()
            self.pages.add(cursor)
            for row in rows:
                self.rows[row.job] = row
                self.sources[row.job] = cursor
                self.loaded[row.job] = time.monotonic()
            self.cursor = token
            if not token:
                self.state = "done"
            elif token in self.pages or len(self.pages) >= self.LIMIT:
                self.state, self.cursor = "limit", ""
            else:
                self.state = "paused"
            if advance:
                advance()
            self.changed()

        self.submit(cursor, fresh, received)

    def verify(self, job, ready, *, select=None):
        if self.state == "checking" or job not in self.sources:
            return
        self.stop.set()
        self.stop = threading.Event()
        previous = self.state
        self.error = ""
        self.state = "checking"
        self.changed()
        source = self.sources[job]

        def checked(rows, _token):
            if previous in ("rate", "error", "cancelled", "search"):
                self.state = "paused" if self.cursor else "done"
            else:
                self.state = previous
            # Replace the complete page. Other jobs can disappear or move too.
            for old, origin in list(self.sources.items()):
                if origin == source:
                    del self.sources[old], self.loaded[old], self.rows[old]
            for row in rows:
                self.rows[row.job] = row
                self.sources[row.job] = source
                self.loaded[row.job] = time.monotonic()
            self.changed()
            ready(select(rows) if select else self.rows.get(job))

        self.submit(source, True, checked, preflight=True)

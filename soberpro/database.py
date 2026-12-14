"""One GUI-thread SQLite connection. Persist only observed time, never an open-ended row."""

import json
import sqlite3
from itertools import pairwise
from pathlib import Path

from .roblox import Game, job_id, number
from .settings import xdg


def default_path():
    return xdg("XDG_DATA_HOME", ".local/share") / "soberpro" / "library.sqlite3"


class Library:
    def __init__(self, path=None):
        path = Path(path or default_path())
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise OSError("Symlink")
        if not path.exists():
            path.touch(mode=0o600, exist_ok=False)
        self.db = sqlite3.connect(path, timeout=0.15)
        self.db.row_factory = sqlite3.Row
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > 1:
            self.db.close()
            raise sqlite3.DatabaseError("Unsupported database version")
        if not version:
            self.db.executescript("""
                BEGIN;
                CREATE TABLE games(
                    place INTEGER PRIMARY KEY, universe INTEGER, title TEXT NOT NULL,
                    image TEXT DEFAULT '', favourite INTEGER DEFAULT 0);
                CREATE TABLE sessions(
                    id INTEGER PRIMARY KEY, place INTEGER NOT NULL,
                    job TEXT NOT NULL, started INTEGER NOT NULL, ended INTEGER NOT NULL,
                    CHECK(ended >= started));
                CREATE INDEX by_place ON sessions(place, ended);
                CREATE INDEX by_time ON sessions(ended);
                PRAGMA user_version=1;
                COMMIT;
            """)

        self.db.execute("CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL)")

    def options(self, key):
        row = self.db.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
        if row:
            try:
                data = json.loads(row[0])
                if isinstance(data, dict):
                    return data
            except (ValueError, TypeError, RecursionError):
                pass
        return {}

    def configure(self, key, options):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", (key, json.dumps(options)))

    def remember(self, game):
        with self.db:
            self.db.execute(
                """
                INSERT INTO games(place,universe,title,image) VALUES(?,?,?,?)
                ON CONFLICT(place) DO UPDATE SET title=excluded.title,
                universe=excluded.universe, image=coalesce(nullif(excluded.image,''),games.image)
            """,
                (number(game.place), number(game.universe), game.title, game.image),
            )

    def known(self, place):
        return self.db.execute("SELECT 1 FROM games WHERE place=?", (place,)).fetchone() is not None

    def favourite(self, place, value):
        with self.db:
            self.db.execute("UPDATE games SET favourite=? WHERE place=?", (bool(value), place))

    def game(self, place):
        row = self.db.execute("SELECT * FROM games WHERE place=?", (place,)).fetchone()
        if row:
            return Game(place, row["universe"], row["title"], image=row["image"])
        return Game(place, None, f"Place {place}")

    def begin(self, place, job, now, universe=None):
        place, job = number(place), job_id(job)
        with self.db:
            prior = self.db.execute(
                "SELECT title,image FROM games WHERE universe=? AND title NOT LIKE 'Place %' LIMIT 1",
                (universe,),
            ).fetchone()
            title, image = prior if prior else (f"Place {place}", "")
            self.db.execute(
                """INSERT INTO games(place,universe,title,image) VALUES(?,?,?,?)
                ON CONFLICT(place) DO UPDATE SET universe=coalesce(excluded.universe,games.universe)
            """,
                (place, universe, title, image),
            )
            return self.db.execute(
                "INSERT INTO sessions(place,job,started,ended) VALUES(?,?,?,?)",
                (place, job, now, now),
            ).lastrowid

    def heartbeat(self, session, now):
        with self.db:
            self.db.execute("UPDATE sessions SET ended=max(ended,?) WHERE id=?", (now, session))

    def favourites(self):
        return list(
            self.db.execute("SELECT * FROM games WHERE favourite ORDER BY title COLLATE NOCASE")
        )

    def recent(self, limit=12):
        return list(
            self.db.execute(
                """
            SELECT games.*,max(ended) AS last FROM games JOIN sessions USING(place)
            GROUP BY place ORDER BY last DESC LIMIT ?
        """,
                (limit,),
            )
        )

    def history(self, limit=30, offset=0):
        return list(
            self.db.execute(
                """
            SELECT sessions.*,title FROM sessions JOIN games USING(place)
            ORDER BY id DESC LIMIT ? OFFSET ?
        """,
                (limit, offset),
            )
        )

    def last_server(self, place):
        return self.db.execute(
            "SELECT job FROM sessions WHERE place=? ORDER BY id DESC LIMIT 1", (place,)
        ).fetchone()

    def visited(self, place, since):
        return {
            r[0]
            for r in self.db.execute(
                "SELECT job FROM sessions WHERE place=? AND ended>=?", (place, since)
            )
        }

    def stats(self):
        return list(
            self.db.execute("""
            SELECT coalesce(max(CASE WHEN title NOT LIKE 'Place %' THEN title END),max(title)) AS name,
                sum(ended-started) AS seconds, count(*) AS visits,
                min(started) AS first, max(ended) AS last
            FROM sessions JOIN games USING(place)
            GROUP BY coalesce(universe,-place) ORDER BY seconds DESC
        """)
        )

    def periods(self, boundaries):
        result = [0] * (len(boundaries) - 1)
        for start, end in self.db.execute(
            "SELECT started,ended FROM sessions WHERE ended>? AND started<?",
            (boundaries[0], boundaries[-1]),
        ):
            for i, (left, right) in enumerate(pairwise(boundaries)):
                result[i] += max(0, min(right, end) - max(left, start))
        return result


class LocalStore:
    """Degrade to read-only empty views if SQLite becomes unavailable during play."""

    def __init__(self, report, path=None):
        self.report = report
        self.available = False
        self.library = None
        try:
            self.library = Library(path)
            self.available = True
        except (sqlite3.Error, OSError):
            self.failed()

    def failed(self):
        self.available = False
        self.report("Baza lokalna niedostępna. Zapis historii i ulubionych został wyłączony.")

    def __getattr__(self, name):
        operation = getattr(Library, name)

        def call(*args, **kwargs):
            if self.available:
                try:
                    return operation(self.library, *args, **kwargs)
                except (sqlite3.Error, OSError):
                    self.failed()
            if name == "game":
                return Game(args[0], None, f"Place {args[0]}")
            if name == "periods":
                return [0] * (len(args[0]) - 1)
            if name == "visited":
                return set()
            if name in ("history", "stats", "recent", "favourites"):
                return []
            return None

        return call

    def close(self):
        if self.library:
            self.library.db.close()

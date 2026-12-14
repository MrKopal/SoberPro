"""Offline views of the user's own library."""

from datetime import datetime

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout

from . import __version__
from .analytics import calendar_bins, duration
from .ui import Choice, button, label, row
from .widgets import (
    ActivityChart,
    Page,
    Panorama,
    action,
    card,
    clear,
    favourite_button,
    meter,
    note,
)


def when(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%d.%m.%Y  %H:%M")


def game_row(layout, suite, item, remove=None):
    game = suite.store.game(item["place"])
    info = note(game.title, "section")
    details = button("Szczegóły", lambda: suite.explorer.open("place:" + str(game.place)))
    widgets = [
        info,
        details,
        button("Serwery", lambda: suite.browse(game)),
        action("Graj", lambda: suite.play(game)),
    ]
    if remove:
        star = favourite_button(suite, remove, "Usuń z ulubionych")
        star.setChecked(True)
        widgets.insert(0, star)
    row(layout, *widgets)


class Overview(Page):
    def __init__(self, suite):
        super().__init__(suite, "Przegląd")
        self.hero = Panorama(suite.window.theme)
        hero = QVBoxLayout(self.hero)
        hero.setContentsMargins(26, 22, 24, 22)
        self.state = label("Sprawdzam instalację…", "muted")
        self.headline = note("Sober", "heading")
        self.headline.setMaximumWidth(360)
        self.clock = label("", "muted")
        self.resolve = button(
            "Pobierz nazwę", lambda: suite.explorer.open(f"place:{suite.current_place}")
        )
        self.resolve.setToolTip("Sprawdź ID miejsca w katalogu Roblox")
        hero.addWidget(self.state)
        hero.addWidget(self.headline)
        hero.addWidget(self.clock)
        hero.addStretch()
        row(
            hero,
            action("Uruchom Sober", suite.launch),
            button("Znajdź grę", lambda: suite.go(2)),
            self.resolve,
            None,
        )
        self.content.addWidget(self.hero)
        self.cross = note("", "section")
        self.health = label("", "muted")
        row(self.content, self.cross, button("Dostosuj", lambda: suite.go(1)))
        self.lists = QVBoxLayout()
        self.lists.setSpacing(12)
        self.content.addLayout(self.lists)
        self.content.addWidget(self.health)

    def update_status(self):
        s = self.s
        self.resolve.setVisible(bool(s.current and s.current.title.startswith("Place ")))
        self.state.setText(s.state)
        self.headline.setText(s.current.title if s.current else "Sober")
        self.clock.setText(
            "Bieżąca sesja   " + duration(s.elapsed())
            if s.current
            else "Brak potwierdzonej sesji gry"
        )
        settings = s.window.settings
        self.cross.setText(
            f"Celownik   ·   {settings.preset}   ·   {s.window.status.text()}"
            + (f"   ·   {settings.shortcut}" if settings.shortcut else "")
        )
        storage = "Baza lokalna dostępna" if s.store.available else "Baza niedostępna"
        self.health.setText(f"SoberPro {__version__}   ·   {storage}   ·   {s.backend}")

    def refresh(self):
        self.update_status()
        clear(self.lists)
        for title, items, page, empty in (
            (
                "Ostatnio grane",
                self.s.store.recent(3),
                6,
                "Połącz się z grą przy otwartym SoberPro.",
            ),
            (
                "Ulubione",
                self.s.store.favourites()[:3],
                4,
                "Wybierz gwiazdkę przy grze w katalogu.",
            ),
        ):
            box = card(self.lists)
            row(
                box,
                label(title, "title"),
                None,
                button(
                    "Pokaż wszystkie" if items else "Odkrywaj gry",
                    lambda p=page if items else 2: self.s.go(p),
                ),
            )
            for item in items:
                game_row(box, self.s, item)
            if not items:
                box.addWidget(note(empty))
        self.lists.addWidget(label("Ostatnia aktywność", "section"))
        last = self.s.store.history(1)
        if last:
            r = last[0]
            text = f"{when(r['started'])}   ·   {r['title']}   ·   {r['job'][:8]}"
        else:
            text = "Brak zapisanych sesji."
        self.lists.addWidget(note(text))


class Favourites(Page):
    def __init__(self, suite):
        super().__init__(suite, "Ulubione")

    def remove(self, place):
        self.s.store.favourite(place, False)
        self.refresh()

    def refresh(self):
        clear(self.content)
        games = self.s.store.favourites()
        if not games:
            row(
                card(self.content),
                note("Dodawaj gry gwiazdką. Twoja lista jest dostępna lokalnie."),
                action("Znajdź grę", lambda: self.s.go(2)),
            )
        for game in games:
            game_row(card(self.content), self.s, game, lambda p=game["place"]: self.remove(p))


class History(Page):
    def __init__(self, suite):
        super().__init__(suite, "Historia sesji")
        self.offset = 0

    def turn(self, offset):
        self.offset = offset
        self.refresh()

    def refresh(self):
        clear(self.content)
        records = self.s.store.history(21, self.offset)
        if not records:
            self.content.addWidget(
                note("Brak historii. Zapis zaczyna się po potwierdzeniu połączenia w logu Sobera.")
            )
            return
        prev = button("Wstecz", lambda: self.turn(self.offset - 20))
        prev.setEnabled(self.offset > 0)
        more = button("Dalej", lambda: self.turn(self.offset + 20))
        more.setEnabled(len(records) > 20)
        row(self.content, label(f"Strona {self.offset // 20 + 1}", "muted"), None, prev, more)
        for item in records[:20]:
            game = self.s.store.game(item["place"])
            box = card(self.content)
            row(
                box,
                note(item["title"], "title"),
                label(when(item["started"]), "muted"),
                label(duration(item["ended"] - item["started"]), "badge"),
            )
            row(
                box,
                note(item["job"]),
                button("Gra", lambda g=game: self.s.explorer.open(f"place:{g.place}")),
                button("Serwery", lambda g=game: self.s.browse(g)),
                button("Dołącz ponownie", lambda g=game, j=item["job"]: self.s.play(g, j)),
            )


class Statistics(Page):
    def __init__(self, suite):
        super().__init__(suite, "Statystyki")
        self.summary = QHBoxLayout()
        self.content.addLayout(self.summary)
        block = card(self.content)
        self.mode = Choice()
        self.mode.setAccessibleName("Zakres wykresu")
        self.mode.addItems(["Dni", "Tygodnie", "Miesiące"])
        self.mode.currentIndexChanged.connect(self.plot)
        self.caption = label("", "section")
        row(block, label("Czas gry", "title"), None, self.caption, self.mode)
        self.chart = ActivityChart(suite.window.theme, self.caption)
        block.addWidget(self.chart)
        self.content.addWidget(label("Najczęściej grane", "title"))
        self.ranking = QVBoxLayout()
        self.content.addLayout(self.ranking)

    def plot(self):
        labels, bounds = calendar_bins(self.mode.currentIndex())
        self.chart.series(labels, self.s.store.periods(bounds))

    def refresh(self):
        clear(self.summary)
        clear(self.ranking)
        data = self.s.store.stats()
        visits = sum(r["visits"] for r in data)
        total = sum(r["seconds"] for r in data)
        for title, value in (
            ("Łącznie", duration(total)),
            ("Sesje", str(visits)),
            ("Średnia sesja", duration(total / max(1, visits))),
        ):
            box = card(self.summary)
            box.addWidget(label(title, "muted"))
            box.addWidget(label(value, "value"))
        self.plot()
        if not data:
            self.ranking.addWidget(note("Nie zarejestrowano jeszcze czasu gry na tym urządzeniu."))
        for r in data:
            box = card(self.ranking)
            row(box, note(r["name"], "section"), label(duration(r["seconds"])))
            box.addWidget(meter(r["seconds"], total, r["name"]))
            box.addWidget(
                note(
                    f"Sesje  {r['visits']}    ·    Pierwsza  {when(r['first'])}"
                    f"    ·    Ostatnia  {when(r['last'])}"
                )
            )

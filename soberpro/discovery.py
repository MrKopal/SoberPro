"""Explorer and cursor-based public server browser."""

import random
import threading
import time
from dataclasses import replace

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from .roblox import lookup
from .ui import Choice, button, label, row
from .widgets import Page, action, card, clear, favourite_button, meter, note


def numeric(value):
    return f"{value:,}".replace(",", " ") if value is not None else "—"


def thumbnail(raw):
    buf = QBuffer()
    buf.setData(QByteArray(raw))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf, b"png")
    if reader.size() == QSize(150, 150):
        return QPixmap.fromImage(reader.read())
    return QPixmap()


class Explorer(Page):
    def __init__(self, suite):
        super().__init__(suite, "Odkrywaj gry")
        self.field = QLineEdit()
        self.field.setMaxLength(512)
        self.field.setPlaceholderText("Nazwa gry, adres Roblox lub ID miejsca")
        self.field.setAccessibleName("Wyszukaj grę")
        self.field.returnPressed.connect(self.search)
        self.find = action("Szukaj", self.search)
        row(self.content, self.field, self.find)
        self.info = note(
            "Możesz też podać universe:ID lub place:ID. Szukasz w publicznym katalogu Roblox."
        )
        self.content.addWidget(self.info)
        self.results = QVBoxLayout()
        self.content.addLayout(self.results)
        self.generation = 0
        self.stop = threading.Event()
        self.games = {}
        self.stars = {}
        self.images = {}
        self.loading = False

    def open(self, query):
        self.s.go(2)
        if self.loading:
            self.s.notify("Poczekaj na zakończenie wyszukiwania.")
            return
        self.field.setText(str(query))
        self.search()

    def cancel(self):
        self.stop.set()
        self.generation += 1
        if self.loading:
            self.render(None, "Wyszukiwanie anulowane.")

    def search(self):
        if self.loading:
            return
        text = self.field.text()
        try:
            lookup(text)
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        self.generation += 1
        self.games.clear()
        self.images.clear()
        self.stars.clear()
        self.loading = True
        self.find.setEnabled(False)
        self.field.setReadOnly(True)
        clear(self.results)
        for _ in range(3):
            block = card(self.results)
            block.addWidget(meter(0, 1, "Wczytywanie"))
            block.addSpacing(36)
        self.info.setText("Wyszukiwanie w Roblox…")
        self.stop.set()
        stop = self.stop = threading.Event()
        version = self.generation
        self.s.work.submit(
            lambda: self.s.api.discover(text, stop=stop),
            lambda games, error: self.render(games, error) if version == self.generation else None,
        )

    def render(self, games, error):
        self.loading = False
        self.find.setEnabled(True)
        self.field.setReadOnly(False)
        clear(self.results)
        if not games:
            self.info.setText(error or "Brak wyników. Spróbuj podać adres strony gry.")
            return
        self.info.setText(
            f"Wyniki ({len(games)})   ·   Gracze online, wizyty i limit graczy na serwerze"
        )
        for game in games:
            self.games[game.place] = game
            self.s.metadata(game)
            self.game_card(game)
        self.refresh()
        version = self.generation
        self.s.work.submit(
            lambda: self.s.api.icons(games), lambda urls, err: self.art(version, urls or {})
        )

    def art(self, version, urls):
        if version != self.generation:
            return
        for place, game in self.games.items():
            url = urls.get(game.universe)
            if url:
                self.games[place] = replace(game, image=url)
                self.s.metadata(self.games[place])
                self.s.work.submit(
                    lambda u=url: self.s.api.image(u),
                    lambda data, err, p=place: self.paint_icon(version, p, data),
                    0,
                )

    def paint_icon(self, version, place, data):
        if data and version == self.generation:
            image = thumbnail(data)
            if not image.isNull():
                self.images[place].setPixmap(
                    image.scaled(
                        88,
                        88,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

    def game_card(self, game):
        place = game.place
        box = card(self.results)
        line = QHBoxLayout()
        box.addLayout(line)
        pic = self.images[place] = QLabel()
        pic.setFixedSize(88, 88)
        pic.setPixmap(self.s.window.windowIcon().pixmap(60, 60))
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        line.addWidget(pic)
        line.addSpacing(6)
        body = QVBoxLayout()
        line.addLayout(body, 1)
        star = self.stars[place] = favourite_button(self.s, lambda: self.star(place))
        title = note(game.title, "title")
        title.setToolTip(f"Place ID {place}  ·  Universe ID {game.universe}")
        row(body, title, star)
        body.addWidget(
            note(
                f"{numeric(game.playing)} online   ·   {numeric(game.visits)} wizyt"
                f"   ·   do {numeric(game.capacity)} osób"
            )
        )
        description = note(game.description or "Brak opisu.", "")
        description.hide()
        toggle = button("Opis", lambda: description.setVisible(description.isHidden()))
        toggle.setCheckable(True)
        row(
            body,
            toggle,
            None,
            button("Serwery", lambda: self.s.browse(self.games[place])),
            action("Graj", lambda: self.s.play(self.games[place])),
        )
        box.addWidget(description)

    def refresh(self):
        fav = {r["place"] for r in self.s.store.favourites()}
        for p, star in self.stars.items():
            star.setChecked(p in fav)
            star.setEnabled(self.s.store.available)

    def star(self, place):
        self.s.store.remember(self.games[place])
        self.s.store.favourite(place, self.stars[place].isChecked())
        self.refresh()


def filtered(servers, mode, visited, descending):
    def keep(server):
        if server.job in visited:
            return False
        if mode == 1:
            return server.playing <= 2
        if mode == 2:
            return server.playing * 4 >= 3 * server.capacity
        return True

    return sorted(filter(keep, servers), key=lambda s: s.playing, reverse=descending)


class Browser(Page):
    def __init__(self, suite):
        super().__init__(suite, "Serwery publiczne")
        self.game = None
        self.cursors = [""]
        self.servers = []
        self.next = ""
        self.version = 0
        self.stop = threading.Event()
        self.loaded = 0
        self.loading = False
        self.title = note("Wybierz grę w katalogu.", "title")
        row(self.content, self.title, button("Wybierz grę", lambda: self.s.go(2)))
        self.options = card(self.content)
        self.rejoin = button("Wróć na ostatni", self.previous)
        self.options.addWidget(self.rejoin)
        self.sort = Choice()
        self.sort.addItems(["Najmniej graczy", "Najwięcej graczy"])
        self.sort.setAccessibleName("Sortuj według liczby graczy")
        self.sort.currentIndexChanged.connect(self.first)
        self.filter = Choice()
        self.filter.addItems(["Dowolne", "0–2 graczy", "Co najmniej 75%"])
        self.filter.setAccessibleName("Zapełnienie")
        self.filter.currentIndexChanged.connect(self.render)
        self.reload = button("", lambda: self.fetch([""], fresh=True), "refresh", "Odśwież od pierwszej strony")
        row(self.options, self.sort, self.filter, None, self.reload)
        self.exclude = QCheckBox("Pomiń odwiedzone w ciągu 24 godz.")
        self.exclude.toggled.connect(self.render)
        row(
            self.options,
            self.exclude,
            None,
            button("Losowy", self.random),
            action("Zmień serwer", self.hop),
        )
        self.status = note("")
        self.back = button("Wstecz", lambda: self.fetch(self.cursors[:-1]))
        self.forward = button("Dalej", lambda: self.fetch(self.cursors + [self.next]))
        row(self.content, self.status, self.back, self.forward)
        self.results = QVBoxLayout()
        self.content.addLayout(self.results)
        self.render()

    def open(self, game):
        self.game = game
        self.cursors = [""]
        self.title.setText(game.title + f"   ·   {game.place}")
        self.first()

    def refresh(self):
        if self.game:
            self.render()

    def previous(self):
        record = self.s.store.last_server(self.game.place)
        if record:
            self.s.play(self.game, record["job"])

    def first(self):
        self.fetch([""])

    def cancel(self):
        self.stop.set()
        self.version += 1
        self.loading = False

    def fetch(self, cursors, *, fresh=False):
        if not self.game:
            return
        self.cancel()
        stop = self.stop = threading.Event()
        version, place, desc = self.version, self.game.place, bool(self.sort.currentIndex())
        self.loading = True
        self.servers, self.next = [], ""
        self.render()

        def complete(result, error):
            if version != self.version:
                return
            self.loading = False
            if result:
                self.loaded = time.monotonic()
                self.cursors = cursors
                self.servers, self.next = result
            self.render()
            if error:
                self.status.setText(error)

        self.s.work.submit(lambda: self.s.api.servers(place, desc, cursors[-1], fresh=fresh, stop=stop), complete)

    def eligible(self):
        visited = set()
        if self.game and self.exclude.isChecked():
            visited = self.s.store.visited(self.game.place, int(time.time()) - 86400)
        return filtered(
            self.servers, self.filter.currentIndex(), visited, bool(self.sort.currentIndex())
        )

    def random(self):
        self.choose(self.eligible())

    def hop(self):
        recent = self.s.store.history(1)
        last = self.s.visit.job if self.s.visit else recent[0]["job"] if recent else None
        self.choose([server for server in self.eligible() if server.job != last])

    def join(self, server):
        if server not in self.servers or self.loading:
            return
        if time.monotonic() - self.loaded > 20:
            self.status.setText("Lista nieaktualna. Odśwież ją i ponownie wybierz serwer.")
            return
        self.s.play(self.game, server.job)

    def choose(self, pool):
        pool = [s for s in pool if s.playing < s.capacity]
        if pool:
            self.join(random.choice(pool))
        else:
            self.s.notify("Brak wolnych serwerów spełniających warunki na tej stronie.")

    def render(self):
        clear(self.results)
        self.rejoin.setVisible(bool(self.game and self.s.store.last_server(self.game.place)))
        self.options.parentWidget().setEnabled(bool(self.game) and not self.loading)
        self.forward.setEnabled(bool(self.next) and not self.loading)
        self.back.setEnabled(len(self.cursors) > 1 and not self.loading)
        if not self.game:
            self.status.setText("Wybierz „Serwery” przy grze w katalogu lub ulubionych.")
            return
        if self.loading:
            self.status.setText("Pobieranie serwerów…")
            return
        rows = self.eligible()
        self.status.setText(
            f"Strona {len(self.cursors)}   ·   {len(rows)} z {len(self.servers)}"
            "   ·   Losowanie i filtry dotyczą tej strony."
        )
        if not rows:
            self.results.addWidget(note("Brak dopasowań. Zmień filtr lub sprawdź następną stronę."))
        for server in rows:
            box = card(self.results)
            ident = label(server.job[:8], "section")
            ident.setToolTip(server.job)
            occupancy = f"{server.playing} / {server.capacity}"
            join = button("Dołącz", lambda srv=server: self.join(srv))
            join.setEnabled(server.playing < server.capacity)
            join.setAccessibleName(f"Dołącz do {server.job}")
            row(
                box,
                ident,
                meter(server.playing, server.capacity, occupancy),
                label(occupancy),
                join,
            )

"""Explorer and cursor-based public server browser."""

import threading
from dataclasses import replace

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PyQt6.QtGui import QImageReader, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from .roblox import lookup
from .ui import button, label, row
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
    """Compatibility for the original three browser filters."""
    from .servers import Filters

    return Filters(("all", "low", "high")[mode], full=False, recent=True,
                   descending=descending).matching(servers, visited=visited)

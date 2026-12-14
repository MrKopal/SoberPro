"""One server browser widget used by the desktop and the gameplay panel."""

from dataclasses import asdict, replace
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QCheckBox, QScrollArea, QSpinBox, QVBoxLayout, QWidget

from .servers import Filters, MODES, Scan, choose
from .ui import Choice, button, label, row
from .widgets import action, card, clear, meter, note


class Browser(QWidget):
    SIZE = 8

    def __init__(self, suite, compact=False):
        super().__init__()
        self.s, self.compact = suite, compact
        self.setObjectName("page")
        self.game = None
        self.retry_timer = QTimer(self)
        self.retry_timer.setInterval(500)
        self.retry_timer.timeout.connect(self.retry_tick)
        self.pending_retry = None
        self.scan = Scan(suite.discovery, suite.work, self.render, self.defer)
        self.editing = False
        self.offset = 0
        self.hopping = False
        self.strategy = "random"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(*((4, 3, 8, 4) if compact else (18, 10, 20, 18)))
        layout.setSpacing(9)
        if not compact:
            row(
                layout,
                label("Serwery publiczne", "heading"),
                None,
                button("Wybierz grę", lambda: suite.go(2)),
                button("", suite.window.hide_settings, "hide", "Ukryj okno"),
            )
        self.title = note("Wybierz grę w katalogu.", "title")
        self.rejoin = button("Wróć na ostatni", self.previous)
        row(layout, self.title, self.rejoin)
        self.options = card(layout)
        self.filter = Choice()
        for code, text in MODES.items():
            self.filter.addItem(text, code)
        self.sort = Choice()
        self.sort.addItems(["Najmniej graczy", "Najwięcej graczy"])
        self.sort.setAccessibleName("Kolejność serwerów")
        self.filter.setAccessibleName("Liczba graczy")
        self.low, self.high = QSpinBox(), QSpinBox()
        for widget, title in ((self.low, "Liczba graczy"), (self.high, "Górna granica")):
            widget.setAccessibleName(title)
            widget.setKeyboardTracking(False)
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            widget.valueChanged.connect(self.changed)
        row(self.options, self.filter, self.low, self.high, None, self.sort)
        self.picks = [button(str(n), lambda v=n: self.exact(v)) for n in (0, 1, 2, 3, 4, 5)]
        for pick in self.picks:
            pick.setCheckable(True)
            pick.setFixedSize(38, 36)
            pick.setObjectName("square")
            pick.setAccessibleName("Dokładnie " + pick.text())
        row(
            self.options,
            label("Dokładnie", "muted"),
            *self.picks,
            None,
            button("Wyczyść", self.reset),
        )
        self.full = QCheckBox("Ukryj pełne")
        self.current = QCheckBox("Pomiń bieżący")
        self.exclude = QCheckBox("Pomiń ostatnie 24 h")
        row(self.options, self.full, self.current, self.exclude, None)
        self.low.setToolTip("Liczba graczy lub początek zakresu")
        self.high.setToolTip("Koniec zakresu włącznie")
        self.filter.currentIndexChanged.connect(self.changed)
        self.sort.currentIndexChanged.connect(self.changed)
        for checkbox in (self.full, self.current, self.exclude):
            checkbox.toggled.connect(self.changed)
        self.reload = button("Odśwież", self.first)
        self.cancel = button("Anuluj", self.scan.cancel)
        self.random_btn = button("Losowy", self.random)
        self.join = action("Zmień serwer", self.hop)
        row(layout, self.reload, self.cancel, None, self.random_btn, self.join)
        self.status = note("")
        layout.addWidget(self.status)
        self.detail = note("Liczba graczy może się zmienić podczas łączenia.")
        layout.addWidget(self.detail)
        self.back = button("Wstecz", lambda: self.turn(-1))
        self.forward = button("Dalej", lambda: self.turn(1))
        self.more = button("Skanuj dalej", lambda: self.scan.more())
        self.page = label("", "muted")
        row(layout, self.page, None, self.more, self.back, self.forward)
        self.results = QVBoxLayout()
        layout.addLayout(self.results)
        layout.addStretch()
        self.capacity = None
        self.apply(Filters())
        self.render()

    def show_status(self):
        view = self.parentWidget()
        while view and not isinstance(view, QScrollArea):
            view = view.parentWidget()
        if view:
            view.ensureWidgetVisible(self.status, 0, 85)

    def defer(self, resume):
        delay = self.s.api.server_wait()
        if not self.isVisible() or not 0 < delay <= 61:
            return False
        self.pending_retry = (self.scan.stop, resume, time.monotonic() + 62)
        self.retry_timer.start()
        self.retry_tick()
        self.show_status()
        return True

    def stop_retry(self):
        self.retry_timer.stop()
        self.pending_retry = None

    def retry_tick(self):
        if not self.pending_retry:
            return
        stop, resume, deadline = self.pending_retry
        if not self.isVisible() or stop.is_set() or stop is not self.scan.stop:
            self.stop_retry()
            return
        delay = self.s.api.server_wait()
        if time.monotonic() + delay > deadline:
            self.stop_retry()
            self.scan.state = "rate"
            self.scan.error = "Limit został wydłużony. Spróbuj ponownie później."
            self.render()
            return
        if delay > 0:
            action = "Sprawdzę serwer i dołączę" if self.scan.state == "checking" else "Wznowię pobieranie"
            self.status.setText(f"Limit Roblox. {action} za {int(delay) + 1} s. Możesz anulować.")
            return
        self.stop_retry()
        self.status.setText("Ponawiam zapytanie do Roblox…")
        resume()

    def hideEvent(self, event):
        if self.pending_retry or self.scan.state == "checking":
            self.scan.cancel()
        super().hideEvent(event)

    def key(self):
        return "browser:" + (
            f"u{self.game.universe}" if self.game.universe else f"p{self.game.place}"
        )

    def options_for(self):
        return Filters.load(self.s.store.options(self.key()))

    def filters(self):
        return Filters(
            self.filter.currentData(),
            self.low.value(),
            self.high.value(),
            self.full.isChecked(),
            self.current.isChecked(),
            self.exclude.isChecked(),
            bool(self.sort.currentIndex()),
        )

    def apply(self, prefs):
        self.editing = True
        self.filter.setCurrentIndex(self.filter.findData(prefs.mode))
        self.low.setValue(prefs.low)
        self.high.setValue(prefs.high)
        self.sort.setCurrentIndex(int(prefs.descending))
        self.full.setChecked(prefs.full)
        self.current.setChecked(prefs.current)
        self.exclude.setChecked(prefs.recent)
        self.editing = False

    def bounds(self, capacity):
        self.capacity = capacity
        self.editing = True
        for widget in (self.low, self.high):
            widget.setRange(0, capacity or 100000)
            widget.setEnabled(bool(capacity))
        self.editing = False
        self.title.setText(
            f"{self.game.title}   ·   " + (f"do {capacity} osób" if capacity else "sprawdzam limit")
        )

    def open(self, game, strategy=None):
        self.scan.stop.set()
        self.game = game
        self.bounds(game.capacity)
        self.hopping = strategy is not None
        self.current.setEnabled(not self.hopping)
        self.full.setEnabled(not self.hopping)
        self.strategy = strategy or "random"
        rules = self.options_for()
        if strategy in ("fewest", "most", "random"):
            rules = Filters(descending=strategy == "most")
        elif strategy in ("exact", "range"):
            rules = Filters(mode=strategy, low=2, high=5)
        if self.hopping:
            rules = replace(rules, full=True, current=True)
        self.apply(rules)
        self.start(False)

    def start(self, fresh):
        self.offset = 0
        self.detail.setText("Liczba graczy może się zmienić podczas łączenia.")
        self.scan.start(self.game.place, self.filters(), fresh)

    def first(self):
        if self.game and self.scan.state not in ("search", "checking"):
            self.start(True)

    def refresh(self):
        if self.game and not self.hopping:
            saved = self.options_for()
            if saved != self.filters():
                self.apply(saved)
                self.start(False)
                return
        self.render()

    def reset(self):
        self.apply(Filters(current=self.hopping))
        self.changed()

    def exact(self, n):
        self.editing = True
        self.filter.setCurrentIndex(self.filter.findData("exact"))
        self.low.setValue(n)
        self.editing = False
        self.changed()

    def changed(self, *_):
        if self.editing or not self.game:
            return
        f = self.filters()
        self.offset = 0
        if not self.hopping:
            self.s.store.configure(self.key(), asdict(f))
        if self.strategy in ("fewest", "most"):
            self.strategy = "most" if f.descending else "fewest"
        if (f.descending, f.full) != (
            self.scan.desc,
            self.scan.full,
        ) or (not self.scan.pages and self.scan.state == "cancelled"):
            self.start(False)
        else:
            if self.scan.state == "checking":
                self.scan.cancel()
            self.render()

    def turn(self, step):
        if self.scan.state == "checking":
            return
        target = max(0, self.offset + self.SIZE * step)
        if step > 0 and target >= len(self.eligible()):
            if self.scan.cursor:
                def advance():
                    if self.offset + self.SIZE == target and target < len(self.eligible()):
                        self.offset = target

                self.scan.more(advance=advance)
            return
        self.offset = target
        self.render()

    def previous(self):
        record = self.s.store.last_server(self.game.place)
        if record:
            self.s.play(self.game, record["job"])

    def active(self):
        v = self.s.visit
        return v.job if v and self.game and v.place == self.game.place else None

    def recent(self):
        return self.s.store.visited(self.game.place, int(time.time()) - 86400)

    def eligible(self):
        f = self.filters()
        if self.hopping:
            f = replace(f, current=True, full=True)
        return f.matching(self.scan.rows.values(), self.active(), self.recent() if f.recent else ())

    def random(self):
        self.select(False)

    def hop(self):
        self.select(True)

    def select(self, hop):
        if not self.game:
            return
        current = self.active()
        if hop and not current:
            last = self.s.store.last_server(self.game.place)
            current = last["job"] if last else None
        selected = choose(
            self.eligible(),
            current if hop else None,
            self.recent(),
            self.strategy if hop else "random",
        )
        if selected:
            # A strategy selects a page first. Only the refreshed page determines
            # the final job. A click on a specific row never uses this selector.
            def select_fresh(rows):
                eligible = set(self.eligible())
                return choose(
                    [row for row in rows if row in eligible],
                    current if hop else None,
                    self.recent(),
                    self.strategy if hop else "random",
                )

            self.verify(selected, hop, select=select_fresh)
        else:
            self.detail.setText(
                "Brak wolnego dopasowania w wynikach. Zmień filtr lub skanuj dalej."
            )

    def verify(self, selected, hop=False, *, select=None):
        if self.s.launcher.busy or self.scan.state in ("search", "checking"):
            return
        generation = self.s.launcher.generation
        visit = self.s.visit

        def ready(fresh):
            self.detail.setText("Liczba graczy może się zmienić podczas łączenia.")
            if (
                generation != self.s.launcher.generation
                or self.s.launcher.busy
                or visit != self.s.visit
            ):
                self.detail.setText("Sesja zmieniła się. Wybierz serwer ponownie.")
            elif (
                fresh
                and fresh in self.eligible()
                and fresh.playing < fresh.capacity
                and (not hop or fresh.job != self.active())
            ):
                self.s.play(self.game, fresh.job)
            else:
                self.detail.setText(
                    "Serwer zniknął z tej strony, jest pełny lub zmienił liczbę graczy. Odśwież wyniki."
                )

        if selected.job not in self.scan.rows:
            self.detail.setText("Serwer nie jest już na liście. Odśwież wyniki.")
            return
        stale = time.monotonic() - self.scan.loaded[selected.job] > 20
        if not stale and self.filters().mode == "all":
            ready(self.scan.rows[selected.job])
        else:
            self.detail.setText("Odświeżam dane serwera przed połączeniem…")
            self.scan.verify(selected.job, ready, select=select)
            self.show_status()

    def render(self):
        scan = self.scan
        if self.pending_retry and (self.pending_retry[0].is_set() or self.pending_retry[0] is not scan.stop):
            self.stop_retry()
        clear(self.results)
        if self.game and not self.capacity and scan.rows:
            self.bounds(max(s.capacity for s in scan.rows.values()))
        f = self.filters()
        self.low.setVisible(f.mode in ("min", "max", "range", "exact"))
        self.high.setVisible(f.mode == "range")
        for i, pick in enumerate(self.picks):
            pick.setVisible(bool(self.capacity and i <= self.capacity))
            pick.setChecked(f.mode == "exact" and f.low == i)
        self.options.parentWidget().setEnabled(bool(self.game))
        self.rejoin.setVisible(
            bool(self.game and not self.compact and self.s.store.last_server(self.game.place))
        )
        checking = scan.state == "checking"
        busy = scan.state in ("search", "checking")
        if not checking and self.detail.text().startswith("Odświeżam"):
            self.detail.setText("Liczba graczy może się zmienić podczas łączenia.")
        self.cancel.setVisible(busy)
        self.more.setVisible(
            bool(scan.cursor and scan.state in ("paused", "cancelled", "error", "rate"))
        )
        self.reload.setEnabled(bool(self.game) and not busy)
        rows = self.eligible() if self.game else []
        if self.offset >= len(rows):
            self.offset = 0
        local_next = self.offset + self.SIZE < len(rows)
        self.forward.setEnabled(not checking and (local_next or bool(scan.cursor and not busy)))
        self.forward.setToolTip("Następne wyniki" if local_next else "Pobierz kolejną stronę z Roblox")
        self.back.setEnabled(self.offset > 0 and not checking)
        self.page.setText(
            f"{self.offset + 1}–{min(self.offset + self.SIZE, len(rows))} z {len(rows)}"
            if rows
            else ""
        )
        self.random_btn.setVisible(not self.hopping)
        self.join.setText("Dołącz" if self.hopping else "Zmień serwer")
        if self.hopping:
            self.detail.setToolTip(
                "Wybór spośród sprawdzonych serwerów. Najpierw pomijamy niedawno odwiedzone."
            )
        for b in (self.random_btn, self.join):
            b.setEnabled(bool(self.game) and not busy and bool(rows))
        if not self.game:
            self.status.setText("Wybierz „Serwery” przy grze w katalogu lub ulubionych.")
            return
        state = {
            "search": "Szukam…",
            "checking": "Weryfikuję serwer…",
            "done": "Koniec listy API",
            "paused": "Wyniki częściowe, dostępna kolejna strona",
            "cancelled": "Anulowano",
            "limit": "Limit stron lub powtórzony kursor",
            "rate": "Przerwano przez limit Roblox",
            "error": "Błąd pobierania",
        }.get(scan.state, "")
        self.status.setText(
            f"{state}   ·   Sprawdzono {len(scan.rows)}   ·   Pasuje {len(rows)}   ·   Stron {len(scan.pages)}"
            + ("\n" + scan.error if scan.error else "")
        )
        if f.mode == "range" and f.low > f.high:
            self.results.addWidget(note("Dolna granica musi być mniejsza lub równa górnej."))
        elif not rows and scan.state != "search":
            self.results.addWidget(
                note("Brak dopasowań na sprawdzonych stronach. Zmień filtr lub odśwież.")
            )
        for server in rows[self.offset : self.offset + self.SIZE]:
            box = card(self.results)
            box.setContentsMargins(14, 6, 12, 6)
            ident = label(server.job[:8], "section")
            ident.setToolTip(server.job)
            occupancy = f"{server.playing} / {server.capacity}"
            join = button("Dołącz", lambda srv=server: self.verify(srv))
            join.setEnabled(not busy and server.playing < server.capacity)
            join.setAccessibleName("Dołącz do " + server.job)
            row(
                box,
                ident,
                meter(server.playing, server.capacity, occupancy),
                label(occupancy),
                join,
            )

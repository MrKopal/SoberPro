"""Desktop shell and links between the independent overlay, library and Sober services."""

import logging
import time
from dataclasses import replace

from PyQt6.QtCore import QPropertyAnimation, QSize, QTimer
from PyQt6.QtGui import QShortcut
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .control_pages import Preferences, SoberPage
from .database import LocalStore
from .discovery import Explorer
from .browser import Browser
from .servers import Discovery
from .library_pages import Favourites, History, Overview, Statistics
from .presence import Presence
from .roblox import Client, join_url
from .sober import Control, Monitor
from .ui import button, label, row, rule
from .visuals import brand_icon
from .widgets import note
from .workers import Workers

NAV = (
    ("Przegląd", "home"),
    ("Celownik", "aim"),
    ("Odkrywaj gry", "search"),
    ("Serwery", "servers"),
    ("Ulubione", "star"),
    ("Statystyki", "chart"),
    ("Historia", "history"),
    ("Sober", "sober"),
    ("Ustawienia", "settings"),
)


class SoberPro(QWidget):
    def __init__(self, window, launcher, path=None):
        super().__init__()
        self.setObjectName("root")
        self.window, self.launcher = window, launcher
        self.backend = "XWayland" if launcher.x11.xwayland else "X11"
        self.banner = note("", "banner")
        self.banner.hide()
        self.expire = QTimer(self)
        self.expire.setSingleShot(True)
        self.expire.timeout.connect(self.banner.hide)
        self.store = LocalStore(self.notify, path)
        self.work = Workers(self)
        self.local = Workers(self)
        self.api = Client()
        self.discovery = Discovery(self.api)
        self.quick = None
        self.requested_game = None
        self.rpc = Presence(self)
        self.control = Control()
        self.monitor = Monitor(self.control.logs)
        self.reading = False
        self.visit = self.session = self.current = None
        self.epoch = 0
        self.started = self.last_save = self.last_rpc = 0
        self.state = "Sprawdzam instalację…"
        self.stack = QStackedWidget()
        self.rail = QWidget()
        self.rail.setObjectName("rail")
        self.build_nav()
        self.overview = Overview(self)
        self.explorer = Explorer(self)
        self.browser = Browser(self)
        self.sober = SoberPage(self)
        self.preferences = Preferences(self)
        self.pages = [
            self.overview,
            window.centralWidget(),
            self.explorer,
            self.browser,
            Favourites(self),
            Statistics(self),
            History(self),
            self.sober,
            self.preferences,
        ]
        body = QHBoxLayout(self)
        body.setContentsMargins(14, 14, 6, 14)
        body.setSpacing(6)
        body.addWidget(self.rail)
        main = QVBoxLayout()
        body.addLayout(main, 1)
        self.transfer = QWidget()
        transfer = QHBoxLayout(self.transfer)
        transfer.setContentsMargins(12, 0, 18, 0)
        self.step = note("", "banner")
        transfer.addWidget(self.step, 1)
        transfer.addWidget(button("Anuluj", launcher.cancel))
        self.transfer.hide()
        main.addWidget(self.transfer)
        main.addWidget(self.banner)
        main.addWidget(self.stack, 1)
        self.effect = QGraphicsOpacityEffect(self.stack)
        self.effect.setOpacity(1)
        self.stack.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setDuration(125)
        self.fade.setStartValue(0.74)
        self.fade.setEndValue(1.0)
        self.pulse = QTimer(self)
        self.pulse.timeout.connect(self.tick)
        self.check = QTimer(self)
        self.check.timeout.connect(self.poll)
        window.takeCentralWidget()
        for page in self.pages:
            view = QScrollArea()
            view.setWidgetResizable(True)
            view.setWidget(page)
            self.stack.addWidget(view)
        window.setCentralWidget(self)
        window.theme.changed.connect(self.theme)
        launcher.can_observe = True
        launcher.automatic = window.settings.auto_switch
        launcher.consent_requested.connect(self.confirm)
        launcher.progress.connect(self.progress)
        launcher.dispatched.connect(self.dispatched)
        launcher.status.connect(self.launch_status)
        launcher.finished.connect(self.launch_result)
        area = window.screen().availableGeometry()
        window.resize(min(1180, area.width() - 24), min(802, area.height() - 58))
        self.theme()
        self.go(0)
        self.presence()
        self.pulse.start(1000)
        self.check.start(3000)
        self.poll()

    def build_nav(self):
        self.nav = QButtonGroup(self)
        box = QVBoxLayout(self.rail)
        box.setContentsMargins(12, 14, 12, 14)
        box.setSpacing(5)
        self.logo, self.brand = QLabel(), label("SoberPro", "brand")
        row(box, self.logo, self.brand, None)
        box.addSpacing(15)
        for i, (title, symbol) in enumerate(NAV):
            if i == 7:
                box.addStretch()
                rule(box)
            item = button(title, lambda index=i: self.go(index), symbol, title)
            item.setCheckable(True)
            item.setObjectName("nav")
            item.setShortcut(f"Alt+{i + 1}")
            self.nav.addButton(item, i)
            box.addWidget(item)
        self.version = label(f"   v{__version__}", "muted")
        box.addWidget(self.version)
        QShortcut("Ctrl+K", self, activated=self.focus_search)

    def focus_search(self):
        self.go(2)
        self.explorer.field.setFocus()
        self.explorer.field.selectAll()

    def resizeEvent(self, event):
        compact = self.width() < 1070
        self.rail.setFixedWidth(72 if compact else 201)
        self.brand.setVisible(not compact)
        self.version.setVisible(not compact)
        for i, (title, _) in enumerate(NAV):
            item = self.nav.button(i)
            item.setText("" if compact else "  " + title)
            item.setShortcut(f"Alt+{i + 1}")
        super().resizeEvent(event)

    def theme(self):
        self.logo.setPixmap(
            brand_icon(self.window.theme.colors).pixmap(QSize(38, 38), self.devicePixelRatioF())
        )
        # The existing theme manager also tints every tagged button on a palette change.
        if not self.nav.button(0).icon().isNull():
            self.stack.update()
        else:
            self.window.apply_theme(initial=True)
        self.preferences.refresh()
        self.overview.hero.update()

    def go(self, index):
        if index != 3:
            self.browser.scan.cancel()
        if index != 2:
            self.explorer.cancel()
        self.nav.button(index).setChecked(True)
        self.stack.setCurrentIndex(index)
        if index != 1:
            self.pages[index].refresh()
        self.fade.stop()
        self.fade.start()

    def refresh_library(self):
        index = self.stack.currentIndex()
        if index in (0, 4, 5, 6):
            self.pages[index].refresh()
        elif index == 3:
            self.browser.render()

    def notify(self, message):
        if self.quick and self.quick.visible():
            self.quick.panel.status(message)
        self.banner.setText(message)
        self.banner.show()
        self.expire.start(14000)

    def launch_status(self, message):
        if not self.launcher.busy:
            self.notify(message)

    def progress(self, text):
        self.transfer.setVisible(bool(text))
        self.step.setText(text)
        if text:
            self.banner.hide()

    def confirm(self, target):
        parent = self.quick.panel if self.quick and self.quick.visible() else self.window
        if parent is self.window and (not self.window.isVisible() or self.window.isMinimized()):
            self.window.showNormal()
        box = QMessageBox(parent)
        box.setWindowTitle("Zmiana serwera")
        box.setText("Zamknąć bieżącą grę i ponownie uruchomić Sober?")
        box.setInformativeText(
            target + "\n\nNiezapisany postęp może zostać utracony. "
            "Poczekamy na normalne zamknięcie gry. Bez wymuszania."
        )
        box.setStandardButtons(QMessageBox.StandardButton.Cancel)
        accept = box.addButton("Zamknij i dołącz", QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        remember = None
        if self.launcher.internal and self.launcher.request.job:
            remember = QCheckBox("Zezwalaj na kolejne restarty przy wyborze serwera w SoberPro")
            box.setCheckBox(remember)
        generation = self.launcher.generation
        respond = self.launcher.guarded(self.launcher.authorise)

        def answer():
            accepted = box.clickedButton() is accept
            if accepted and remember and remember.isChecked() and self.launcher.phase == "consent" and generation == self.launcher.generation:
                self.window.settings.auto_switch = self.launcher.automatic = True
                self.preferences.auto.setChecked(True)
                self.window.changed.emit()
            respond(accepted)
            box.deleteLater()

        box.finished.connect(answer)
        box.open()

    def dispatched(self):
        if self.launcher.phase == "starting" and self.visit:
            # Even a rejoin to the same job starts a new observed session.
            self.finish()
            self.current = self.visit = None
            self.presence()
        self.epoch += 1
        self.check.setInterval(500)

    def launch(self):
        self.launcher.start()

    def browse(self, game):
        self.go(3)
        self.browser.open(game)

    def play(self, game, job=None):
        if self.launcher.busy:
            self.notify("Poczekaj na zakończenie poprzedniego uruchomienia.")
            return
        try:
            url = join_url(game.place, job)
            self.requested_game = game
        except ValueError:
            self.notify("Nie można uruchomić gry. Sprawdź identyfikatory miejsca i serwera.")
            return
        self.launcher.start(url, internal=True)

    def launch_result(self, success):
        if not success:
            self.requested_game = None

    @property
    def current_place(self):
        return self.visit.place if self.visit else None

    def poll(self):
        if not self.reading:
            self.reading = True
            epoch = self.epoch

            def deliver(result, error):
                if epoch != self.epoch:
                    self.reading = False
                    self.poll()
                    return
                self.observed(result, error)

            self.local.submit(self.monitor.poll, deliver)

    def observed(self, result, error):
        self.reading = False
        if error:
            self.state = "Nie można sprawdzić Flatpaka lub logów"
            visit = None
        else:
            installed, count, visit = result
            interval = (
                500
                if self.launcher.phase in ("starting", "connecting")
                else 3000
                if count or self.launcher.busy
                else 10000
            )
            self.check.setInterval(interval)
            self.state = (
                "Brak instalacji Sobera"
                if not installed
                else "Zainstalowany   ·   Zatrzymany"
                if not count
                else "Zainstalowany   ·   Działa"
                if count == 1
                else "Kilka instancji   ·   Śledzenie wstrzymane"
            )
        if visit != self.visit:
            self.finish()
            self.visit = visit
            self.current = self.store.game(visit.place) if visit else None
            self.started = int(time.time())
            self.start_clock = time.monotonic()
            if visit and self.requested_game and visit.place == self.requested_game.place:
                self.current = self.requested_game
                self.requested_game = None
            self.update_tracking()
            self.resolve_current()
            self.refresh_library()
            self.presence()
            if self.window.settings.tracking:
                logging.getLogger(__name__).info(
                    "event=session_transition connected=%s", bool(visit)
                )
        instance = self.monitor.instance
        self.launcher.observed(visit, instance[2] if instance else None)
        self.tick()

    def elapsed(self):
        return int(time.monotonic() - self.start_clock) if self.visit else 0

    def finish(self):
        if self.session:
            self.store.heartbeat(self.session, self.started + self.elapsed())
            self.session = None

    def update_tracking(self):
        if not self.window.settings.tracking:
            self.finish()
        elif self.visit and not self.session:
            if self.current.universe and not self.current.title.startswith("Place "):
                self.store.remember(self.current)
            self.session = self.store.begin(
                self.visit.place, self.visit.job, int(time.time()), self.visit.universe
            )
            self.last_save = time.monotonic()
            if self.store.available:
                self.current = self.store.game(self.visit.place)

    def resolve_current(self, manual=False):
        """Automatic lookups require explicit consent, including for external launches."""
        visit = self.visit
        if (
            not visit
            or not (manual or self.window.settings.resolve_titles)
            or (not self.current.title.startswith("Place ") and self.current.image)
        ):
            return

        def resolved(games, error):
            if self.visit != visit or not (manual or self.window.settings.resolve_titles):
                return
            if not games:
                self.notify(error or "Brak tytułu dla tego miejsca.")
                return
            game = games[0]
            self.metadata(game)

            def artwork(urls, error):
                if (
                    urls
                    and game.universe in urls
                    and self.visit == visit
                    and (manual or self.window.settings.resolve_titles)
                ):
                    self.metadata(replace(game, image=urls[game.universe]))

            self.work.submit(lambda: self.api.icons([game]), artwork)

        self.work.submit(lambda: self.api.discover(f"place:{visit.place}"), resolved)

    def metadata(self, game):
        if game.place == self.current_place:
            self.current = game
            self.presence()
        if self.store.known(game.place):
            self.store.remember(game)
            if self.stack.currentIndex() != 3:
                self.refresh_library()

    def presence(self):
        self.last_rpc = time.monotonic()
        self.rpc.sync(self.window.settings, self.current, self.started)

    def tick(self):
        now = time.monotonic()
        if self.session and now - self.last_save >= 10:
            self.store.heartbeat(self.session, self.started + self.elapsed())
            self.last_save = now
            if self.stack.currentIndex() == 5:
                self.pages[5].refresh()
        if now - self.last_rpc > 30:
            self.presence()
        if self.stack.currentIndex() == 0:
            self.overview.update_status()
        elif self.stack.currentIndex() == 7:
            self.sober.update_status()

    def close_services(self):
        self.fade.stop()
        self.expire.stop()
        self.pulse.stop()
        self.check.stop()
        self.browser.scan.cancel()
        if self.quick:
            self.quick.close()
        self.api.cancelled.set()
        self.work.close()
        self.local.close()
        self.rpc.stop()
        self.finish()
        self.store.close()

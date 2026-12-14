"""Small, lazy, focusable gameplay panel. No fullscreen input surface."""

from PyQt6.QtCore import QPropertyAnimation, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QGridLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from Xlib import error as xerror
from .analytics import duration
from .browser import Browser
from .discovery import thumbnail
from .friends import Contacts
from .overlay import qt_game_rect
from .shortcuts import QuickShortcut
from .ui import button, label, row
from .visuals import STYLE, brand_icon, icon
from .widgets import card, note


def placement(game, screen, size):
    visible = game.intersected(screen)
    center = visible.center() if not visible.isEmpty() else screen.center()
    w, h = min(size.width(), screen.width()), min(size.height(), screen.height())
    return QRect(
        max(screen.left(), min(center.x() - w // 2, screen.right() - w + 1)),
        max(screen.top(), min(center.y() - h // 2, screen.bottom() - h + 1)),
        w,
        h,
    )


class QuickController:
    def __init__(self, suite):
        self.s = suite
        self.panel = None
        self.keys = QuickShortcut(suite, self.toggle)

    def visible(self):
        return self.panel is not None and self.panel.isVisible()

    def ensure(self):
        if self.panel is None:
            self.panel = Panel(self.s)
        return self.panel

    def toggle(self):
        if self.visible():
            modal = QApplication.activeModalWidget()
            if modal and modal.parentWidget() is self.panel and hasattr(modal, "reject"):
                modal.reject()
            self.panel.dismiss()
            return
        game = self.s.launcher.x11.active_game()
        if game:
            self.ensure().present(game)
        elif self.s.window.isVisible():
            self.s.notify("Najpierw aktywuj okno Sobera.")

    def preview(self):
        self.ensure().present(None)

    def sync(self, game):
        self.keys.sync(bool(game or self.visible()))

    def close(self):
        if self.panel:
            self.panel.dismiss(False)
            self.panel.deleteLater()
        self.keys.close()


class Panel(QWidget):
    def __init__(self, suite):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.s = suite
        self.setWindowTitle("SoberPro Quick Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.game_id = 0
        self.art = None
        self.observed_visit = None
        self.tiles = {}
        self.last_rect = None
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.root = QWidget()
        self.root.setObjectName("quick")
        self.outer.addWidget(self.root)
        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(17, 14, 17, 14)
        layout.setSpacing(10)
        self.logo = QLabel()
        self.back = button("", lambda: self.go(0), "back", "Wróć")
        self.hint = label("", "badge")
        self.title = label("SoberPro", "brand")
        row(
            layout,
            self.back,
            self.logo,
            self.title,
            None,
            self.hint,
            button("", self.dismiss, "close", "Zamknij · Esc"),
        )
        self.info = note("", "banner")
        self.info.hide()
        self.cancel = button("Anuluj", suite.launcher.cancel)
        self.cancel.hide()
        row(layout, self.info, self.cancel)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.effect = QGraphicsOpacityEffect(self.stack)
        self.stack.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setStartValue(0.76)
        self.fade.setEndValue(1.0)
        self.fade.setDuration(105)
        home = self.page()
        hero = card(home)
        self.picture = QLabel()
        self.picture.setFixedSize(68, 68)
        self.name = note("Sober", "title")
        self.session = note("")
        line = row(hero, self.picture)
        v = QVBoxLayout()
        line.addLayout(v, 1)
        v.addWidget(self.name)
        v.addWidget(self.session)
        self.resolve = button("Pobierz nazwę", self.resolve_game)
        v.addWidget(self.resolve)
        self.actions = []
        grid = QGridLayout()
        grid.setSpacing(9)
        home.addLayout(grid)
        for i, (text, symbol, callback) in enumerate(
            (
                ("Zmień serwer", "hop", lambda: self.go(1)),
                ("Dołącz do znajomego", "friends", lambda: self.go(3)),
                ("Serwery", "servers", lambda: self.browse()),
                ("Połącz ponownie", "refresh", self.rejoin),
                ("Celownik", "aim", lambda: self.go(4)),
                ("Otwórz SoberPro", "home", lambda: self.studio(0)),
            )
        ):
            b = button("  " + text, callback, symbol, text)
            b.setObjectName("launch" if i == 0 else "quickButton")
            b.setMinimumHeight(52)
            self.actions.append(b)
            grid.addWidget(b, i // 2, i % 2)
        self.preset = note("")
        home.addWidget(self.preset)
        home.addStretch()
        hop = self.page()
        hop.addWidget(note("Wybierz sposób zmiany", "title"))
        for key, title in (
            ("random", "Losowy serwer"),
            ("fewest", "Najmniej graczy"),
            ("most", "Najwięcej graczy"),
            ("exact", "Dokładnie 2 graczy · zmień liczbę lub dołącz"),
            ("range", "Zakres liczby graczy"),
            ("filters", "Bieżące filtry"),
            (None, "Otwórz listę serwerów"),
        ):
            hop.addWidget(button(title, lambda k=key: self.browse(k)))
        hop.addWidget(button("Połącz ponownie", self.rejoin))
        hop.addStretch()
        self.browser = Browser(suite, True)
        self.wrap(self.browser)
        self.contacts = Contacts(suite)
        self.wrap(self.contacts)
        cross = self.page()
        self.toggle = button("", suite.window.toggle)
        self.toggle.setCheckable(True)
        self.toggle.setMaximumWidth(200)
        row(cross, self.toggle, None, button("Pełny edytor", lambda: self.studio(1)))
        self.grid = QGridLayout()
        cross.addLayout(self.grid)
        cross.addStretch()
        self.timer = QTimer(self)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.update_game)
        suite.window.theme.changed.connect(self.theme)
        suite.window.changed.connect(self.crosshair)
        suite.launcher.progress.connect(self.progress)
        suite.launcher.status.connect(self.status)
        suite.launcher.finished.connect(self.finished)
        QApplication.instance().focusWindowChanged.connect(self.focus_changed)
        QShortcut("Escape", self, activated=self.dismiss)
        self.theme()
        self.go(0)

    def wrap(self, body):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(body)
        self.stack.addWidget(area)

    def page(self):
        body = QWidget()
        body.setObjectName("page")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(5, 5, 10, 5)
        layout.setSpacing(9)
        self.wrap(body)
        return layout

    def theme(self):
        c = self.s.window.theme.colors
        self.setStyleSheet(
            STYLE.substitute(c)
            + """
            QWidget#quick {background:%s; border:1px solid %s; border-radius:22px;}
            QPushButton#quickButton {background:%s; border:1px solid %s; border-radius:17px; font-weight:600;}
            QPushButton#quickButton:hover {background:%s;}
            QPushButton {padding:7px 10px;}
            QLineEdit,QComboBox,QSpinBox {padding:6px 9px;}
        """
            % (c["surface"], c["outline"], c["tile"], c["outline"], c["hover"])
        )
        self.logo.setPixmap(brand_icon(c).pixmap(32, 32))
        for b in self.findChildren(QPushButton):
            if b.property("symbol"):
                b.setIcon(
                    icon(
                        b.property("symbol"),
                        c["on_primary" if b.objectName() == "launch" else "text"],
                    )
                )
        for key, tile in self.tiles.items():
            self.s.window.tint_tile(tile, key)

    def crosshair(self):
        cfg = self.s.window.settings
        self.preset.setText(
            f"Celownik   ·   {cfg.preset}   ·   {cfg.size} px   ·   "
            + (cfg.shortcut or "bez skrótu")
            + ("   ·   wyłączony" if not cfg.enabled else "")
        )
        self.toggle.setText("Włączony" if cfg.enabled else "Wyłączony")
        self.toggle.setChecked(cfg.enabled)
        if self.stack.currentIndex() == 4:
            for i, key in enumerate(self.s.window.tiles):
                if key not in self.tiles:
                    tile = button("", lambda k=key: self.s.window.assign("preset", k), tip=key)
                    tile.setObjectName("tile")
                    tile.setFixedSize(66, 58)
                    tile.setIconSize(QSize(40, 40))
                    tile.setCheckable(True)
                    self.s.window.tint_tile(tile, key)
                    self.grid.addWidget(tile, i // 7, i % 7)
                    self.tiles[key] = tile
                self.tiles[key].setChecked(key == cfg.preset)

    def go(self, index):
        if index != 2:
            self.browser.scan.cancel()
        if index != 3:
            self.contacts.cancel()
        self.title.setText(("SoberPro", "Zmień serwer", "Serwery", "Znajomi", "Celownik")[index])
        self.logo.setVisible(index == 0)
        self.back.setVisible(index != 0)
        self.stack.setCurrentIndex(index)
        self.stack.currentWidget().verticalScrollBar().setValue(0)
        self.fade.stop()
        self.fade.start()
        self.crosshair()
        if index == 3:
            self.contacts.load()
        self.position()

    def browse(self, strategy=None):
        if self.s.current:
            self.browser.open(self.s.current, strategy)
            self.go(2)

    def rejoin(self):
        if not self.s.visit or not self.s.visit.job or not self.s.current or self.s.current.place != self.s.visit.place:
            self.status("Brak potwierdzonego ID bieżącego serwera.")
            return
        if not self.s.launcher.busy:
            self.s.play(self.s.current, self.s.visit.job)

    def studio(self, index):
        self.dismiss(False)
        self.s.go(index)
        self.s.window.showNormal()
        self.s.window.raise_()
        self.s.window.activateWindow()

    def resolve_game(self):
        if self.s.visit:
            self.s.resolve_current(manual=True)

    def update_game(self):
        s = self.s
        if self.game_id:
            try:
                games = s.launcher.x11.games()
                game = next((w for w in games if w.xid == self.game_id), None)
                if game:
                    self.position(game)
                elif not s.launcher.busy:
                    self.dismiss(False)
                    return
            except (OSError, RuntimeError, xerror.XError, xerror.ConnectionClosedError):
                self.dismiss(False)
                return
        cfg = s.window.settings
        self.hint.setText((cfg.quick_shortcut + "  ·  " if cfg.quick_shortcut else "") + "Esc")
        current = s.current
        if self.observed_visit != s.visit and not s.launcher.busy:
            self.observed_visit = s.visit
            if self.stack.currentIndex() in (1, 2):
                if not current or (self.browser.game and self.browser.game.place != current.place):
                    self.go(0)
                else:
                    self.browser.render()
        self.name.setText(current.title if current else "Sober")
        self.resolve.setVisible(
            bool(current and (current.title.startswith("Place ") or not current.image))
        )
        self.resolve.setText(
            "Pobierz nazwę i ikonę"
            if not current or current.title.startswith("Place ")
            else "Pobierz ikonę"
        )
        self.session.setText(
            "Połączono   ·   " + duration(s.elapsed())
            if s.visit
            else s.state + "   ·   Brak potwierdzonej gry"
        )
        for i in (0, 2, 3):
            self.actions[i].setEnabled(bool(current and s.visit) and not s.launcher.busy)
        if current and current.image and self.art != current.image:
            self.art = url = current.image
            self.picture.setPixmap(self.logo.pixmap())

            def done(raw, error):
                if self.art == url and raw:
                    self.picture.setPixmap(
                        thumbnail(raw).scaled(
                            68,
                            68,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )

            s.work.submit(lambda: s.api.image(url), done, 0)
        elif not current or not current.image:
            if self.art != "":
                self.art = ""
                self.picture.setPixmap(brand_icon(s.window.theme.colors).pixmap(62, 62))

    def position(self, game=None):
        if game:
            area = qt_game_rect(game, self.s.launcher.x11.monitors(), QGuiApplication.screens())
            if area:
                self.last_rect = area.toAlignedRect()
        area = self.last_rect or self.s.window.frameGeometry()
        screen = QGuiApplication.screenAt(area.center()) or self.s.window.screen()
        size = QSize(600, 445) if self.stack.currentIndex() == 0 else QSize(630, 630)
        bounds = placement(area, screen.availableGeometry(), size)
        if self.geometry() != bounds:
            self.setGeometry(bounds)

    def present(self, game):
        self.game_id = game.xid if game else 0
        self.last_rect = None
        self.observed_visit = self.s.visit
        if not self.s.launcher.busy:
            self.status("")
        if self.stack.currentIndex() == 2:
            if not self.s.current or self.browser.game.place != self.s.current.place:
                self.go(0)
            else:
                if not self.browser.hopping:
                    self.browser.apply(self.browser.options_for())
                self.browser.start(False)
        elif self.stack.currentIndex() == 3:
            self.contacts.load()
        self.crosshair()
        self.position(game)
        self.update_game()
        if game and not self.game_id:
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.timer.start()

    def progress(self, text):
        self.cancel.setVisible(bool(text))
        if text:
            self.status(text)

    def status(self, text):
        self.info.setVisible(bool(text))
        self.info.setText(text)

    def finished(self, success):
        self.cancel.hide()
        if success and self.isVisible():
            self.dismiss(False)

    def focus_changed(self, window):
        if self.isVisible() and window is not self.windowHandle() and not self.s.launcher.busy:
            QTimer.singleShot(0, self.check_focus)

    def check_focus(self):
        if (
            self.isVisible()
            and not self.isActiveWindow()
            and not QApplication.activePopupWidget()
            and not self.s.launcher.busy
        ):
            self.dismiss(False)

    def dismiss(self, restore=True):
        self.hide()
        self.timer.stop()
        self.fade.stop()
        self.effect.setOpacity(1)
        self.browser.scan.cancel()
        self.contacts.cancel()
        if restore and self.game_id:
            self.s.launcher.x11.activate_game(self.game_id)
        self.game_id = 0

    def closeEvent(self, event):
        self.dismiss()
        event.accept()

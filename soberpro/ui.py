"""Crosshair picker and a separate troubleshooting dialog."""

from pathlib import Path

from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .library import CATEGORIES, PRESETS
from .overlay import Renderer, import_png
from .settings import Settings
from .visuals import STYLE, Preview, brand_icon, icon
from .theme import Theme, OPTIONS, readable

FEATURED = (
    "Cross",
    "Pinpoint",
    "Scope",
    "Ring",
    "Dot",
    "Bracket",
    "Hollow",
    "Diamond",
    "Peak",
    "Delta",
    "Heart",
    "Daisy",
    "Bow",
    "Kitten",
    "Paw",
    "Twinkle",
    "Nova",
    "Atom",
    "Pixel love",
    "Bolt",
)


def label(text, style=""):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def button(text, action, symbol="", tip=""):
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if symbol:
        b.setProperty("symbol", symbol)
        b.setIconSize(QSize(19, 19))
    if not text:
        b.setFixedSize(38, 38)
        b.setObjectName("square")
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if action:
        b.clicked.connect(lambda: action())
    return b


def row(parent, *items):
    line = QHBoxLayout()
    line.setSpacing(10)
    for item in items:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    parent.addLayout(line)
    return line


def rule(layout):
    line = QFrame()
    line.setObjectName("line")
    line.setFixedHeight(1)
    layout.addWidget(line)


class Choice(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        icon("drop", self.palette().windowText().color().name()).paint(
            p, self.width() - 26, (self.height() - 18) // 2, 18, 18
        )
        p.end()


class Switch(QPushButton):
    def __init__(self, theme, title):
        super().__init__()
        self.theme = theme
        self.setCheckable(True)
        self.setAccessibleName(title)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        colors = self.theme.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(colors["text"]) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(QColor(colors["primary" if self.isChecked() else "handle"]))
        p.drawRoundedRect(1, 1, 44, 24, 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(colors["on_primary" if self.isChecked() else "surface"]))
        p.drawEllipse(24 if self.isChecked() else 4, 4, 18, 18)
        p.end()


class MainWindow(QMainWindow):
    changed = pyqtSignal()
    shortcut_requested = pyqtSignal(str)
    launch_requested = pyqtSignal(str)
    selected_window = pyqtSignal(int)

    def __init__(self, settings, renderer):
        super().__init__()
        QApplication.setStyle("Fusion")
        font = QFont()
        font.setFamilies(["Inter", "Adwaita Sans", "Noto Sans", "sans-serif"])
        self.setFont(font)
        self.theme = Theme(self, settings.theme)
        settings.theme = self.theme.choice
        self.setStyleSheet(STYLE.substitute(self.theme.colors))
        self.setWindowTitle("SoberPro")
        self.setWindowIcon(QApplication.windowIcon())
        self.settings, self.renderer = settings, renderer
        self.events = []
        self.category = "Wszystkie"
        self.tiles = {}
        area = self.screen().availableGeometry()
        self.resize(min(990, area.width() - 24), min(694, area.height() - 66))
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 18, 28, 22)
        layout.setSpacing(17)
        self.build_settings()
        self.logo = QLabel()
        self.status = label("Gotowy do gry", "muted")
        self.light = label("●")
        self.hide_button = button("Ukryj okno", self.hide_settings, "hide")
        self.hide_button.setToolTip("Aby wrócić, otwórz SoberPro z menu aplikacji.")
        row(
            layout,
            self.logo,
            label("Celownik", "brand"),
            None,
            self.light,
            self.status,
            self.hide_button,
            button("", self.advanced.open, "settings", "Ustawienia"),
        )
        rule(layout)
        body = QHBoxLayout()
        body.setSpacing(30)
        layout.addLayout(body, 1)
        library, editor = QVBoxLayout(), QVBoxLayout()
        library.setSpacing(14)
        editor.setSpacing(14)
        body.addLayout(library, 11)
        body.addLayout(editor, 10)
        self.build_library(library)
        self.build_editor(editor)
        rule(layout)
        self.switch = Switch(self.theme, "Włącz lub wyłącz celownik")
        self.switch.clicked.connect(self.toggle)
        self.toggle_label = label("")
        self.key = label("", "badge")
        self.key.setFixedHeight(24)
        self.notice = label("", "muted")
        self.notice.setWordWrap(True)
        self.notice.setMaximumWidth(250)
        self.launch = button("  Uruchom Roblox", lambda: self.launch_requested.emit(""))
        self.launch.setObjectName("launch")
        self.launch.setIconSize(QSize(20, 20))
        self.launch.setFixedSize(244, 49)
        row(layout, self.switch, self.toggle_label, self.key, None, self.notice, self.launch)
        self.theme.changed.connect(self.apply_theme)
        self.apply_theme(initial=True)

    def select_theme(self):
        self.settings.theme = self.theme.choice = self.themes.currentData()
        self.theme.refresh()
        self.update_source()
        self.changed.emit()

    def update_source(self):
        source = self.theme.source
        fallback = self.theme.choice == "dms" and source != "DMS"
        self.source.setText(
            ("Brak palety DMS · używam " if fallback else "Aktywny motyw: ") + source
        )

    def apply_theme(self, initial=False):
        c = self.theme.colors
        if not initial:
            self.setStyleSheet(STYLE.substitute(c))
            for name, tile in self.tiles.items():
                if name != "PNG":
                    self.tint_tile(tile, name)
        self.update_source()
        brand = brand_icon(c)
        self.logo.setPixmap(brand.pixmap(QSize(34, 34), self.devicePixelRatioF()))
        self.launch.setIcon(icon("play", c["on_primary"]))
        for b in self.findChildren(QPushButton):
            symbol = b.property("symbol")
            if symbol:
                artwork = icon(symbol, c["text"])
                if b.isCheckable():
                    artwork.addPixmap(
                        icon(symbol, c["on_container"]).pixmap(20, 20),
                        QIcon.Mode.Normal,
                        QIcon.State.On,
                    )
                b.setIcon(artwork)
        for color, b in self.swatches.items():
            b.setStyleSheet(
                f"QPushButton#square {{background:{color};border:2px solid {c['surface']};border-radius:15px;}}"
                f"QPushButton#square:hover, QPushButton#square:focus {{border-color:{c['text']};}}"
            )
        self.update_controls()
        self.switch.update()

    def build_library(self, layout):
        self.filter = button(self.category, None, "drop")
        self.filter.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu = QMenu(self.filter)
        for name in (self.category, *CATEGORIES):
            menu.addAction(name, lambda checked=False, n=name: self.set_category(n))
        self.filter.setMenu(menu)
        self.starred = button("", self.fill_grid, "star", "Pokaż ulubione")
        self.starred.setCheckable(True)
        row(
            layout,
            label("Biblioteka", "title"),
            None,
            self.filter,
            self.starred,
            button(" Import PNG", self.import_image, "upload"),
        )
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumWidth(368)
        self.scroll.setMinimumHeight(200)
        panel = QWidget()
        panel.setObjectName("grid")
        self.scroll.setWidget(panel)
        self.grid = QGridLayout(panel)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.grid.setContentsMargins(0, 0, 9, 0)
        self.grid.setSpacing(9)
        self.empty = label("Wybierz celownik i kliknij gwiazdkę obok nazwy.", "muted")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.scroll, 1)
        for name in dict.fromkeys((*FEATURED, *PRESETS)):
            self.make_tile(name)
        if not self.renderer.image.isNull():
            self.make_tile("PNG")
        self.fill_grid()

    def make_tile(self, name):
        tile = button("", lambda: self.assign("preset", name), tip=name)
        tile.setObjectName("tile")
        tile.setCheckable(True)
        tile.setMaximumWidth(16777215)
        tile.setMinimumWidth(44)
        tile.setFixedHeight(76)
        tile.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        tile.setIconSize(QSize(44, 44))
        self.tint_tile(tile, name)
        self.tiles[name] = tile

    def tint_tile(self, tile, name):
        c = self.theme.colors
        sample = Renderer(Settings(preset=name, size=32, color=c["text"]))
        sample.image = self.renderer.image
        art = QIcon(QPixmap.fromImage(sample.render(2)))
        if name != "PNG" and c["on_container"] != c["text"]:
            sample.settings.color = c["on_container"]
            art.addPixmap(QPixmap.fromImage(sample.render(2)), QIcon.Mode.Normal, QIcon.State.On)
        tile.setIcon(art)

    def set_category(self, name):
        self.category = name
        self.filter.setText(name)
        self.starred.setChecked(False)
        self.fill_grid()

    def fill_grid(self):
        while self.grid.count():
            self.grid.takeAt(0).widget().hide()
        if self.starred.isChecked():
            names = self.settings.favorites
        elif self.category == "Wszystkie":
            names = (["PNG"] if "PNG" in self.tiles else []) + list(
                dict.fromkeys((*FEATURED, *PRESETS))
            )
        else:
            names = CATEGORIES[self.category]
        for i, name in enumerate(names):
            tile = self.tiles[name]
            self.grid.addWidget(tile, i // 5, i % 5)
            tile.show()
        for col in range(5):
            self.grid.setColumnStretch(col, 1)
        if not names:
            self.grid.addWidget(self.empty, 0, 0, 1, 5)
            self.empty.show()
        self.scroll.verticalScrollBar().setValue(0)

    def build_editor(self, layout):
        self.name = label("", "title")
        self.favorite = button("", self.toggle_favorite, "star", "Dodaj do ulubionych")
        self.favorite.setCheckable(True)
        self.preview = Preview(self.renderer, self.theme)
        row(
            layout,
            self.name,
            None,
            self.favorite,
            button("", self.preview.cycle, "scene", "Zmień tło podglądu"),
        )
        layout.addWidget(self.preview, 1)
        for title, name, low, high, suffix in (
            ("Rozmiar", "size", 4, 512, " px"),
            ("Krycie", "opacity", 0, 100, "%"),
        ):
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(title)
            slider.setRange(low, high)
            slider.setValue(getattr(self.settings, name))
            spin = QSpinBox()
            spin.setAccessibleName(title)
            spin.setRange(low, high)
            spin.setSuffix(suffix)
            spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
            spin.setFixedSize(76, 34)
            spin.setValue(slider.value())
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            slider.valueChanged.connect(lambda value, n=name: self.assign(n, value))
            caption = label(title)
            caption.setFixedWidth(66)
            line = row(layout, caption, slider, spin)
            line.setSpacing(15)
        self.palette_row = QWidget()
        colors = QHBoxLayout(self.palette_row)
        colors.setContentsMargins(0, 0, 0, 0)
        colors.setSpacing(8)
        colors.addWidget(label("Kolor"))
        colors.addStretch()
        self.swatches = {}
        for color in ("#ffffff", "#45ff65", "#44e3ff", "#2288ff", "#ff82c4", "#ff565f", "#ffdb65"):
            b = button("", lambda c=color: self.assign("color", c), tip=color)
            b.setFixedSize(30, 30)
            self.swatches[color] = b
            colors.addWidget(b)
        self.custom = button("", self.pick_color, "add", "Wybierz inny kolor")
        self.custom.setFixedSize(30, 30)
        self.custom.setStyleSheet("QPushButton#square {border-radius:15px;}")
        colors.addWidget(self.custom)
        layout.addWidget(self.palette_row)
        self.original = label("PNG · Oryginalne kolory obrazu", "muted")
        self.original.setFixedHeight(30)
        layout.addWidget(self.original)

    def build_settings(self):
        self.advanced = QDialog(self)
        self.advanced.setWindowTitle("Ustawienia")
        self.advanced.resize(470, 520)
        layout = QVBoxLayout(self.advanced)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        self.themes = Choice()
        self.themes.setAccessibleName("Motyw aplikacji")
        for code, title in OPTIONS.items():
            self.themes.addItem(title, code)
        self.themes.setCurrentIndex(self.themes.findData(self.theme.choice))
        self.themes.currentIndexChanged.connect(self.select_theme)
        self.source = label("", "muted")
        row(layout, label("Motyw aplikacji"), None, self.themes)
        layout.addWidget(self.source)
        title = "Automatycznie ukrywaj okno po uruchomieniu Robloxa"
        caption = label(title)
        caption.setWordWrap(True)
        self.auto_hide = Switch(self.theme, title)
        self.auto_hide.setChecked(self.settings.auto_hide)
        self.auto_hide.clicked.connect(lambda checked: self.assign("auto_hide", checked))
        row(layout, caption, self.auto_hide)
        rule(layout)
        form = QFormLayout()
        self.hotkey = QLineEdit(self.settings.shortcut)
        self.hotkey.setPlaceholderText("np. F8 lub Ctrl+F8")
        row(
            layout,
            label("Skrót"),
            self.hotkey,
            button("Zastosuj", lambda: self.shortcut_requested.emit(self.hotkey.text().strip())),
        )
        self.shortcut_status = label("", "muted")
        self.shortcut_status.setWordWrap(True)
        layout.addWidget(self.shortcut_status)
        layout.addLayout(form)
        for key, title in (("offset_x", "Przesunięcie X"), ("offset_y", "Przesunięcie Y")):
            spin = QSpinBox()
            spin.setRange(-2000, 2000)
            spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            spin.setSuffix(" px")
            spin.setValue(getattr(self.settings, key))
            spin.valueChanged.connect(lambda value, k=key: self.assign(k, value))
            form.addRow(title, spin)
        self.windows = Choice()
        self.windows.addItem("Automatycznie", 0)
        self.windows.currentIndexChanged.connect(
            lambda: self.selected_window.emit(self.windows.currentData() or 0)
        )
        form.addRow("Okno gry", self.windows)
        rule(layout)
        layout.addWidget(label("Diagnostyka", "title"))
        self.diagnostic = label("", "muted")
        self.launch_status = label("", "muted")
        for text in (self.diagnostic, self.launch_status):
            text.setWordWrap(True)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(text)
        layout.addStretch()
        row(
            layout,
            button("Eksportuj dziennik", self.export),
            None,
            button("Gotowe", self.advanced.accept),
        )

    def hide_settings(self):
        self.advanced.hide()
        self.hide()

    def game_confirmed(self):
        if self.settings.auto_hide:
            self.hide_settings()

    def launch_busy(self, busy):
        if busy:
            self.notice.clear()
        self.launch.setEnabled(not busy)
        self.launch.setText("  Uruchamianie…" if busy else "  Uruchom Roblox")

    def launch_finished(self, success):
        if success:
            self.notice.clear()
            return
        message = self.launch_status.text()
        if "już działa" in message:
            self.notice.setText("Zamknij Sober i spróbuj ponownie.")
        elif "nie jest zainstalowany" in message:
            self.notice.setText("Najpierw zainstaluj Sober.")
        else:
            self.notice.setText("Nie udało się uruchomić gry. Sprawdź Ustawienia.")

    def update_controls(self):
        s = self.settings
        self.switch.setChecked(s.enabled)
        self.toggle_label.setText("Celownik włączony" if s.enabled else "Celownik wyłączony")
        c = self.theme.colors
        self.light.setStyleSheet("color:" + c["primary" if s.enabled else "muted"])
        self.key.setText(s.shortcut)
        self.key.setVisible(bool(s.shortcut))
        self.name.setText("Własny PNG" if s.preset == "PNG" else s.preset)
        self.favorite.setVisible(s.preset != "PNG")
        favorite = s.preset in s.favorites
        self.favorite.setChecked(favorite)
        self.favorite.setToolTip("Usuń z ulubionych" if favorite else "Dodaj do ulubionych")
        self.palette_row.setVisible(s.preset != "PNG")
        self.original.setVisible(s.preset == "PNG")
        for name, tile in self.tiles.items():
            tile.setChecked(s.preset == name)
        for color, b in self.swatches.items():
            b.setIcon(icon("check", readable(color)) if color == s.color else QIcon())
        self.custom.setIcon(
            icon("add", c["text"]) if s.color in self.swatches else icon("check", s.color)
        )
        self.preview.update()

    def assign(self, name, value):
        setattr(self.settings, name, value)
        if name in ("size", "opacity", "offset_x", "offset_y"):
            self.preview.update()
        else:
            self.update_controls()
        self.changed.emit()

    def toggle(self):
        self.assign("enabled", not self.settings.enabled)

    def toggle_favorite(self):
        s = self.settings
        if s.preset in s.favorites:
            s.favorites.remove(s.preset)
        else:
            s.favorites.append(s.preset)
        self.update_controls()
        if self.starred.isChecked():
            self.fill_grid()
        self.changed.emit()

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.settings.color), self, "Kolor celownika")
        if color.isValid():
            self.assign("color", color.name())

    def import_image(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Import PNG", "", "PNG (*.png)")
        if not filename:
            return
        try:
            destination, image = import_png(filename)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Import PNG", str(exc))
            return
        self.renderer.image = image
        self.settings.image = destination
        if "PNG" in self.tiles:
            self.tiles.pop("PNG").deleteLater()
        self.make_tile("PNG")
        self.set_category("Wszystkie")
        self.assign("preset", "PNG")

    def update_windows(self, games):
        values = [(0, "Automatycznie")] + [(g.xid, f"Sober · 0x{g.xid:x}") for g in games]
        if [self.windows.itemData(i) for i in range(self.windows.count())] == [
            v[0] for v in values
        ]:
            return
        selected = self.windows.currentData()
        self.windows.blockSignals(True)
        self.windows.clear()
        for xid, name in values:
            self.windows.addItem(name, xid)
        self.windows.setCurrentIndex(max(0, self.windows.findData(selected)))
        self.windows.blockSignals(False)
        if selected != self.windows.currentData():
            self.selected_window.emit(self.windows.currentData() or 0)

    def export(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, "Diagnostyka", "SoberPro.txt", "Tekst (*.txt)"
        )
        if filename:
            try:
                Path(filename).write_text(
                    self.diagnostic.text() + "\n\n" + "\n".join(self.events), encoding="utf-8"
                )
            except OSError as exc:
                QMessageBox.warning(self, "Eksport", str(exc))

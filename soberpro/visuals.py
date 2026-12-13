"""Interface artwork, independent of the overlay paint loop."""

from pathlib import Path
from random import Random
from string import Template
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap, QPolygonF
from PyQt6.QtWidgets import QWidget
from PyQt6.QtSvg import QSvgRenderer
from .library import draw_svg, path, dot, ring

from .theme import mix

ICONS = {
    "close": path("M9 9L31 31M9 31L31 9",3),
    "friends": '<circle cx="15" cy="12" r="7" stroke-width="3"/>' + path("M3 35Q3 23 15 23Q27 23 27 35M27 6Q38 12 27 18M30 23Q38 25 38 34",3),
    "hop": path("M4 10H10Q15 10 20 20T30 30H36M30 24L36 30L30 36M4 30H10Q14 30 16 26M24 14Q27 10 31 10H36M30 4L36 10L30 16",3),
    "home": path("M4 17L20 4L36 17V35H25V23H15V35H4Z", 3),
    "aim": ring(13, 3) + path("M20 2V12M20 28V38M2 20H12M28 20H38",3) + dot(2),
    "search": '<circle cx="17" cy="17" r="12" stroke-width="3"/>' + path("M26 26L36 36", 3),
    "servers": path("M5 6H35V17H5ZM5 23H35V34H5Z", 3) + dot(2,11,11) + dot(2,11,28),
    "chart": path("M6 4V35H36M14 26V18M23 26V8M32 26V13",3),
    "history": path("M5 18A15 15 0 1 1 7 28M4 8V18H14M20 12V21L27 25",3),
    "sober": path("M5 5H35V29H5ZM13 36H27M20 30V35",3),
    "refresh": path("M34 16A15 15 0 1 0 34 25M34 5V16H23",3),
    "hide": path("M5 5L35 35M14 10Q27 5 38 20L32 27M26 30Q13 35 2 20L8 13", 3)
    + path("M15 15A7 7 0 0 0 25 25", 3),
    "settings": path("M5 11H10M18 11H35M5 29H22M30 29H35", 3)
    + '<circle cx="14" cy="11" r="4" stroke-width="3"/><circle cx="26" cy="29" r="4" stroke-width="3"/>',
    "upload": path("M20 26V5M10 15L20 5L30 15M5 25V34H35V25", 3),
    "play": path("M10 5L35 20L10 35Z", 3, True),
    "back": path("M33 20H7L19 8M7 20L19 32", 3),
    "drop": path("M10 15L20 25L30 15", 3),
    "scene": path("M4 32L15 14L23 24L28 18L37 32Z", 3) + dot(4, 26, 9),
    "check": path("M6 20L16 30L34 10", 4),
    "add": path("M20 6V34M6 20H34", 3),
    "star": path("M20 3L25 14L37 16L28 24L30 36L20 30L10 36L12 24L3 16L15 14Z", 3),
}


BRAND = (Path(__file__).resolve().parents[1] / "packaging/soberpro.svg").read_text()


def brand_icon(colors=None):
    svg = BRAND
    if colors is not None:  # Only the in-app logo follows the selected palette.
        svg = svg.replace("#102d29", colors["on_primary"]).replace("#88e3c2", colors["primary"])
        svg = svg.replace("#f3fff9", colors["primary"])
    renderer = QSvgRenderer(svg.encode())
    result = QIcon()
    for size in (16, 24, 32, 48, 68, 128, 256):
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        renderer.render(painter)
        painter.end()
        result.addPixmap(pix)
    return result


def icon(name, color, size=20):
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_svg(p, ICONS[name], color, pix.rect())
    p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def landscape(p, w, h, colors):
    """Layered dusk ridges with a moon and procedurally drawn pines."""
    rng = Random(42)
    sky = QLinearGradient(0, 0, 0, h)
    accent = colors["primary"]
    night = mix("#090f12", accent, 0.14)
    horizon = mix(accent, "#fff4d8", 0.65)
    for stop, col in [(0, night), (0.42, mix(night, accent, 0.65)), (0.7, horizon), (1, accent)]:
        sky.setColorAt(stop, QColor(col))
    p.fillRect(0, 0, w, h, sky)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(64):
        p.setBrush(QColor(255, 255, 255, rng.randint(80, 210)))
        r = rng.uniform(0.35, 1.1)
        p.drawEllipse(QPointF(rng.random() * w, rng.random() * h * 0.46), r, r)
    p.setBrush(QColor("#fff6e3"))
    p.drawEllipse(QPointF(w * 0.72, h * 0.33), h * 0.085, h * 0.085)
    for layer, (amount, levels) in enumerate(
        (
            (0.69, [0.59, 0.48, 0.56, 0.45, 0.53, 0.63, 0.54, 0.48, 0.54, 0.42, 0.49]),
            (0.49, [0.46, 0.56, 0.62, 0.56, 0.68, 0.73, 0.68, 0.63, 0.59, 0.56, 0.48]),
            (0.31, [0.52, 0.62, 0.72, 0.74, 0.78, 0.85, 0.77, 0.71, 0.67, 0.59, 0.55]),
            (0.14, [0.68, 0.74, 0.79, 0.87, 0.91, 0.94, 0.88, 0.84, 0.77, 0.72, 0.69]),
            (0, [0.83, 0.88, 0.93, 0.97, 1, 1, 0.97, 0.94, 0.93, 0.85, 0.82]),
        )
    ):
        p.setBrush(QColor(mix(night, mix(accent, horizon, 0.38), amount)))
        ridge = []
        for i in range(201):
            k = min(i // 20, 9)
            y = (levels[k] + (levels[k + 1] - levels[k]) * (i / 20 - k)) * h + rng.uniform(-2, 2)
            x = w * i / 200
            ridge.append(QPointF(x, y))
            if layer >= 2 and rng.random() < 0.53:
                height = rng.uniform(0.01, 0.055) * h * (layer - 1) * (abs(i - 100) / 80 + 0.32)
                for j in range(3):
                    base = y + 3 - height * j * 0.23
                    half = height * (0.17 - 0.035 * j)
                    p.drawPolygon(
                        QPolygonF(
                            [
                                QPointF(x - half, base),
                                QPointF(x + half, base),
                                QPointF(x, base - height * 0.55),
                            ]
                        )
                    )
        p.drawPolygon(QPolygonF(ridge + [QPointF(w, h), QPointF(0, h)]))


class Preview(QWidget):
    def __init__(self, renderer, theme):
        super().__init__()
        self.renderer = renderer
        self.theme = theme
        self.scene = 0
        self.setMinimumHeight(174)
        self.background = None

    def cycle(self):
        self.scene = (self.scene + 1) % 3
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 22, 22)
        p.setClipPath(clip)
        w, h, dpr = self.width(), self.height(), self.devicePixelRatioF()
        if self.scene:
            p.fillRect(self.rect(), QColor("#242627" if self.scene == 1 else "#f0f1f1"))
        else:
            key = w, h, dpr, self.theme.colors["primary"]
            if self.background != key:
                self.sky = QPixmap(round(w * dpr), round(h * dpr))
                self.sky.setDevicePixelRatio(dpr)
                brush = QPainter(self.sky)
                brush.setRenderHint(QPainter.RenderHint.Antialiasing)
                landscape(brush, w, h, self.theme.colors)
                brush.end()
                self.background = key
            p.drawPixmap(0, 0, self.sky)
        image = self.renderer.render(dpr)
        side = min(image.width() / dpr, h - 16, w - 16)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF((w - side) / 2, (h - side) / 2, side, side), image)
        p.end()


STYLE = Template("""
QMainWindow, QDialog, QWidget#root, QScrollArea, QWidget#grid { background:$surface; }
QWidget { color:$text; font-size:14px; selection-background-color:$container; selection-color:$on_container; }
QWidget#rail, QFrame#card { background:$tile; border-radius:18px; }
QWidget#page { background:$surface; }
QPushButton#nav { background:transparent; text-align:left; border:1px solid transparent;
    border-radius:13px; padding:11px 12px; color:$muted; }
QPushButton#nav:hover { background:$hover; color:$text; }
QPushButton#nav:checked { background:$container; color:$on_container; font-weight:650; }
QPushButton#nav:focus, QPushButton#accent:focus { border:1px solid $primary; }
QPushButton#accent { background:$primary; color:$on_primary; font-weight:700; padding:9px 18px; }
QPushButton#accent:hover { background:$hot; }
QPushButton:disabled, QPushButton#accent:disabled { background:$tile; color:$muted; }
QLabel#heading { font-size:26px; font-weight:700; }
QLabel#value { font-size:21px; font-weight:650; }
QLabel#section { font-size:15px; font-weight:650; }
QLabel#banner { background:$container; color:$on_container; padding:10px 14px; border-radius:12px; }
QProgressBar { background:$track; border:none; border-radius:4px; max-height:8px; }
QProgressBar::chunk { background:$primary; border-radius:4px; }
QLabel#brand { font-size:20px; font-weight:700; }
QLabel#title { font-size:18px; font-weight:650; }
QLabel#muted { color:$muted; font-size:13px; }
QLabel#badge { color:$on_container; background:$container; border-radius:10px; padding:3px 9px; font-size:12px; }
QFrame#line { background:$outline; max-height:1px; }
QComboBox, QPushButton, QLineEdit, QSpinBox { background:$control; border:1px solid $outline;
    border-radius:12px; padding:8px 12px; font-weight:500; }
QPushButton { border-radius:18px; }
QComboBox QAbstractItemView { background:$tile; color:$text; }
QComboBox::drop-down { border:0; width:24px; }
QSlider:horizontal { min-height:24px; }
QPushButton:hover { background:$hover; border-color:$primary; }
QPushButton:pressed { background:$pressed; }
QPushButton:checked { background:$container; border:1px solid $primary; color:$on_container; }
QPushButton:focus, QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border-color:$primary; }
QPushButton#square { padding:0; }
QPushButton#tile { background:$tile; padding:0; border-radius:18px; border:2px solid transparent; }
QPushButton#tile:hover, QPushButton#tile:focus { background:$hover; border-color:$handle; }
QPushButton#tile:checked { background:$container; border:2px solid $primary; }
QPushButton#launch { color:$on_primary; background:$primary; border:0; border-radius:24px;
    font-weight:700; font-size:16px; }
QPushButton#launch:hover { background:$hot; }
QPushButton#launch:pressed { background:$down; }
QPushButton#launch:disabled { color:$muted; background:$track; }
QSlider::groove:horizontal { height:8px; border-radius:4px; background:$track; }
QSlider::sub-page:horizontal { background:$primary; border-radius:4px; }
QSlider::handle:horizontal { background:$primary; border:2px solid $surface; width:6px;
    margin:-8px 0; border-radius:5px; }
QSlider::handle:horizontal:hover { background:$hot; }
QScrollArea { border:0; }
QScrollBar:vertical { width:6px; background:transparent; }
QScrollBar::handle:vertical { background:$handle; border-radius:3px; min-height:32px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
QMenu { background:$tile; border:1px solid $outline; padding:5px; }
QMenu::item { padding:7px 25px; border-radius:5px; }
QMenu::item:selected { background:$container; color:$on_container; }
QPushButton::menu-indicator { width:0; }
QToolTip { color:$text; background:$control; border:1px solid $outline; padding:4px; }
""")

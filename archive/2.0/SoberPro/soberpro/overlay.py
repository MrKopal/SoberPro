"""QPainter rendering and the prototype's QCursor + precise 8 ms timer."""

import hashlib
import math
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QImage, QImageReader, QPainter, QPen
from Xlib import X
from Xlib.ext import shape
from PyQt6.QtWidgets import QWidget

from .settings import DATA
from .library import PRESETS, draw_svg


def read_png(path):
    if Path(path).stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Plik PNG przekracza limit 64 MiB.")
    reader = QImageReader(str(path))
    if bytes(reader.format()).lower() != b"png":
        raise ValueError("Wybierz obraz PNG.")
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 16_777_216:
        raise ValueError("PNG jest uszkodzony lub przekracza limit 16 megapikseli.")
    reader.setAllocationLimit(128)
    image = reader.read()
    if image.isNull():
        raise ValueError("Nie można odczytać PNG: " + reader.errorString())
    return image


def import_png(path):
    image = read_png(path)
    # Store only a decoded/re-encoded image in our own data directory.
    directory = DATA / "assets"
    directory.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()[:24]
    target = directory / (digest + ".png")
    if not image.save(str(target), "PNG"):
        raise OSError("Nie można zapisać obrazu w katalogu danych aplikacji.")
    return str(target), image


class Renderer:
    def __init__(self, settings):
        self.settings = settings
        self.image = QImage()
        self.cache = QImage()
        self.cache_key = None

    def render(self, dpr=1.0):
        s = self.settings
        key = (s.preset, s.color, s.size, s.opacity, s.image, self.image.cacheKey(), dpr)
        if key == self.cache_key:
            return self.cache
        side = s.size + 8
        image = QImage(math.ceil(side * dpr), math.ceil(side * dpr),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(dpr)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        c = side / 2
        radius = s.size / 2
        if s.preset == "PNG":
            if not self.image.isNull():
                ratio = min(s.size / self.image.width(), s.size / self.image.height())
                w, h = self.image.width() * ratio, self.image.height() * ratio
                p.drawImage(QRectF(c - w / 2, c - h / 2, w, h), self.image)
        elif s.preset == "Dot":
            p.setPen(QPen(QColor("black"), 2))
            p.setBrush(QColor(s.color))
            p.drawEllipse(QPointF(c, c), radius, radius)
        elif s.preset in ("Cross", "Ring"):
            for color, width in (("black", 5), (s.color, 2)):
                p.setPen(QPen(QColor(color), width))
                if s.preset == "Ring":
                    p.drawEllipse(QPointF(c, c), radius - 1, radius - 1)
                else:
                    gap = min(5, radius / 3)
                    for x1, y1, x2, y2 in (
                        (c-radius, c, c-gap, c), (c+gap, c, c+radius, c),
                        (c, c-radius, c, c-gap), (c, c+gap, c, c+radius),
                    ):
                        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        else:
            draw_svg(p, PRESETS[s.preset], s.color, QRectF(4,4,s.size,s.size))
        if s.opacity < 100:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.fillRect(QRectF(0,0,side,side), QColor(0,0,0, int(255*s.opacity/100)))
        p.end()
        self.cache, self.cache_key = image, key
        return image


def qt_game_rect(game, monitors, screens):
    """Translate native X coordinates relative to a screen origin, not desktop zero."""
    for screen in screens:
        native = monitors.get(screen.name())
        if native is None:
            continue
        x, y, w, h = native
        center_x, center_y = game.x + game.width / 2, game.y + game.height / 2
        if x <= center_x < x + w and y <= center_y < y + h:
            logical = screen.geometry()
            scale_x, scale_y = logical.width() / w, logical.height() / h
            return QRectF(
                logical.x() + (game.x - x) * scale_x,
                logical.y() + (game.y - y) * scale_y,
                game.width * scale_x, game.height * scale_y,
            )
    # Single-screen fallback is unambiguous. Mixed-monitor guessing is unsafe.
    if len(screens) == 1:
        screen = screens[0]
        dpr = screen.devicePixelRatio()
        return QRectF(game.x / dpr, game.y / dpr, game.width / dpr, game.height / dpr)
    return None


class Overlay(QWidget):
    failure = pyqtSignal(str)
    repaired = pyqtSignal(str)

    def __init__(self, settings, renderer, x11):
        super().__init__()
        self.settings, self.renderer, self.x11 = settings, renderer, x11
        self.game_rect = None
        self.clip = QRect()
        self.reason = "brak focusu"
        self.setWindowTitle("SoberPro Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.X11BypassWindowManagerHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self.follow_mouse)
        self.refresh()

    def refresh(self):
        side = self.settings.size + 8
        self.setFixedSize(side, side)
        self.update()
        self.set_game(self.game_rect)

    def set_game(self, rectangle):
        self.game_rect = rectangle
        if rectangle is None or not self.settings.enabled or not self.settings.opacity or (
            self.settings.preset == "PNG" and self.renderer.image.isNull()
        ):
            self.reason = ("Disabled" if not self.settings.enabled else
                           "brak aktywnego okna" if rectangle is None else
                           "krycie 0%" if not self.settings.opacity else "brak PNG")
            self.timer.stop()
            self.hide()
        else:
            if not self.timer.isActive():
                self.timer.start()
            self.follow_mouse()

    def follow_mouse(self):
        if self.game_rect is None:
            self.hide()
            return
        pos = QCursor.pos()
        if not self.game_rect.contains(QPointF(pos)):
            self.reason = "kursor poza grą"
            self.hide()
            return
        self.place(QPointF(pos))

    def place(self, anchor):
        try:
            self._place(anchor)
        except Exception as exc:
            self.set_game(None)
            self.failure.emit("Mapowanie / SHAPE: " + type(exc).__name__)

    def verify(self):
        if self.reason or self.game_rect is None or not self.settings.enabled:
            return
        window = self.x11.window(int(self.winId()))
        if not self.isVisible() or window.get_attributes().map_state != X.IsViewable:
            self.repaired.emit("Ponowne mapowanie")
            self.hide()
            self.set_game(self.game_rect)
        elif window.shape_get_rectangles(shape.SK.Input).rectangles:
            self.repaired.emit("Naprawa SHAPE")
            self.x11.make_clickthrough(window.id)

    def _place(self, anchor):
        anchor += QPointF(self.settings.offset_x, self.settings.offset_y)
        pos = QPoint(round(anchor.x() - self.width() / 2),
                     round(anchor.y() - self.height() / 2))
        clip = self.game_rect.translated(-pos.x(), -pos.y()).toAlignedRect().intersected(self.rect())
        if clip.isEmpty():
            self.reason = "offset poza grą"
            self.hide()
            return
        if clip != self.clip:
            self.clip = clip
            self.update()
        if self.pos() != pos:
            self.move(pos)
        if not self.isVisible():
            if not self.reason:
                self.repaired.emit("Przywrócenie okna Qt")
            xid = int(self.winId())
            self.x11.make_clickthrough(xid)
            self.show()
            # Some QPA versions change the shape while mapping.
            self.x11.make_clickthrough(int(self.winId()))
        self.reason = ""

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setClipRect(self.clip)
        p.drawImage(QPointF(0, 0), self.renderer.render(self.devicePixelRatioF()))
        p.end()



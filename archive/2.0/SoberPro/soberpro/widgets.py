"""Small native components shared by suite pages."""

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
from PyQt6.QtWidgets import QFrame, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from .analytics import duration
from .ui import button, label, row
from .visuals import icon, landscape


def favourite_button(suite, callback, title="Ulubione"):
    star = button("", callback, "star", title)
    star.setCheckable(True)
    star.setIcon(icon("star", suite.window.theme.colors["text"]))
    return star


def action(text, callback):
    widget = button(text, callback)
    widget.setObjectName("accent")
    return widget


def note(text, style="muted"):
    widget = label(text, style)
    widget.setWordWrap(True)
    widget.setMinimumWidth(80)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return widget


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


def card(layout):
    panel = QFrame()
    panel.setObjectName("card")
    box = QVBoxLayout(panel)
    box.setContentsMargins(18, 14, 18, 14)
    box.setSpacing(9)
    layout.addWidget(panel)
    return box


def meter(value, total, name):
    bar = QProgressBar()
    bar.setRange(0, 1000)
    bar.setValue(int(1000 * value / max(1, total)))
    bar.setTextVisible(False)
    bar.setAccessibleName(name)
    return bar


class Page(QWidget):
    def __init__(self, suite, title):
        super().__init__()
        self.setObjectName("page")
        self.s = suite
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 10, 22, 18)
        self.box.setSpacing(16)
        row(
            self.box,
            label(title, "heading"),
            None,
            button("", suite.window.hide_settings, "hide", "Ukryj okno"),
        )
        self.content = QVBoxLayout()
        self.content.setSpacing(10)
        self.box.addLayout(self.content)
        self.box.addStretch()

    def refresh(self):
        pass


class Panorama(QWidget):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.setMinimumHeight(176)
        self.setStyleSheet("QLabel {color:#ffffff} QLabel#muted {color:#e5f1ee}")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 22, 22)
        p.setClipPath(clip)
        landscape(p, self.width(), self.height(), self.theme.colors)
        fade = QLinearGradient(0, 0, self.width() * 0.8, 0)
        fade.setColorAt(0, QColor(7, 18, 24, 245))
        fade.setColorAt(0.55, QColor(7, 18, 24, 202))
        fade.setColorAt(1, QColor(7, 18, 24, 0))
        p.fillRect(self.rect(), fade)
        p.end()


class ActivityChart(QWidget):
    def __init__(self, theme, caption):
        super().__init__()
        self.theme, self.caption = theme, caption
        self.data = []
        self.setMinimumHeight(180)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Czas gry. Przełączaj okresy strzałkami.")

    def sizeHint(self):
        return QSize(500, 198)

    def series(self, labels, values):
        self.labels, self.data = labels, values
        self.select(len(values) - 1)

    def select(self, index):
        self.index = min(len(self.data) - 1, max(0, index))
        text = f"{self.labels[self.index]}   ·   {duration(self.data[self.index])}"
        self.caption.setText(text)
        self.setAccessibleDescription(text)
        self.update()

    def mouseMoveEvent(self, event):
        if self.data:
            self.select(int(event.position().x() / self.width() * len(self.data)))

    def keyPressEvent(self, event):
        if self.data and event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.select(self.index + (1 if event.key() == Qt.Key.Key_Right else -1))
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        if not self.data:
            return
        c = self.theme.colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width() / len(self.data), self.height() - 34
        p.setPen(QColor(c["outline"]))
        for y in range(5):
            p.drawLine(0, int(y * height / 4), self.width(), int(y * height / 4))
        top = max(max(self.data), 1)
        for i, value in enumerate(self.data):
            h, x = height * value / top, i * width
            active = i == self.index
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["primary" if active else "handle"]))
            if h:
                p.drawRoundedRect(QRectF(x + width * 0.2, height - h, width * 0.6, h), 6, 6)
            p.setPen(QColor(c["text" if active else "muted"]))
            p.drawText(
                QRectF(x, height + 6, width, 25), Qt.AlignmentFlag.AlignCenter, self.labels[i]
            )
        if self.hasFocus():
            p.setPen(QColor(c["primary"]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.index * width + 1, 1, width - 2, self.height() - 2), 8, 8)
        p.end()

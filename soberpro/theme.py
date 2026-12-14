"""Read-only desktop color sources and Material surface roles."""

import configparser
import json
import os
import re
from pathlib import Path

from PyQt6.QtCore import QEvent, QFileSystemWatcher, QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

from .settings import xdg


MANUAL = {
    "forest": ("Leśna zieleń", "#101915", "#e0eae2", "#89dbac"),
    "ocean": ("Ocean", "#101820", "#e0eaf4", "#85cfff"),
    "amber": ("Bursztyn", "#1d1811", "#f5e7d6", "#ffba62"),
    "coral": ("Koral", "#201615", "#f6e2df", "#ffa397"),
    "paper": ("Jasna mięta", "#f3fbf7", "#14201d", "#006b59"),
}
OPTIONS = {
    "auto": "Automatycznie",
    "dms": "Pobierz z DMS",
    "system": "Systemowy (KDE / Qt)",
    **{key: data[0] for key, data in MANUAL.items()},
}


def mix(base, tint, amount):
    a, b = QColor(base), QColor(tint)
    return QColor(
        *(round(x + (y - x) * amount) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))
    ).name()


def luminance(color):
    def linear(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, QColor(color).getRgbF()[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def readable(bg, preferred=None, minimum=4.5):
    light = luminance(bg)
    if preferred:
        low, high = sorted((light, luminance(preferred)))
        if (high + 0.05) / (low + 0.05) >= minimum:
            return preferred
    return "#000000" if light > 0.179 else "#ffffff"


def roles(surface, text, primary, **extra):
    text = readable(surface, text)
    tile = extra.get("surface_container", mix(surface, text, 0.055))
    control = extra.get("surface_container_high", mix(surface, text, 0.095))
    container = extra.get("primary_container", mix(tile, primary, 0.22))
    on_primary = readable(primary, extra.get("on_primary"))
    return dict(
        surface=surface,
        text=text,
        tile=tile,
        control=control,
        primary=primary,
        on_primary=on_primary,
        container=container,
        on_container=readable(container, extra.get("on_primary_container", text)),
        muted=readable(surface, extra.get("on_surface_variant", mix(surface, text, 0.73))),
        outline=extra.get("outline_variant", mix(surface, text, 0.18)),
        track=extra.get("surface_container_highest", mix(surface, text, 0.22)),
        handle=extra.get("outline", mix(surface, text, 0.52)),
        hover=mix(tile, primary, 0.11),
        pressed=mix(tile, primary, 0.17),
        hot=mix(primary, on_primary, 0.08),
        down=mix(primary, on_primary, 0.15),
    )


def read_json(path):
    try:
        if path.is_file() and path.stat().st_size <= 2_000_000:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def dms_palette(file, session):
    data = read_json(file)
    colors = data.get("colors")
    if not isinstance(colors, dict):
        return None
    light = read_json(session).get("isLightMode")
    mode = ("light" if light else "dark") if isinstance(light, bool) else data.get("mode")
    if mode not in ("light", "dark"):
        mode = "dark" if "dark" in colors else "light"
    group = colors.get(mode)
    if not isinstance(group, dict):
        return None
    values = {
        k: QColor("#" + v.lstrip("#")).name()
        for k, v in group.items()
        if isinstance(v, str) and re.fullmatch(r"#?[0-9a-fA-F]{6}", v)
    }
    surface = values.get("surface") or values.get("background")
    text = values.get("on_surface") or values.get("on_background")
    if surface and text and "primary" in values:
        return roles(
            surface,
            text,
            values["primary"],
            **{
                k: values[k]
                for k in (
                    "on_primary",
                    "primary_container",
                    "on_primary_container",
                    "surface_container",
                    "surface_container_high",
                    "surface_container_highest",
                    "on_surface_variant",
                    "outline",
                    "outline_variant",
                )
                if k in values
            },
        )
    return None


def kde_palette(file):
    cfg = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)

    def rgb(section, key):
        parts = (cfg.get(section, key, fallback="") or "").split(",")
        if len(parts) >= 3 and all(c.strip().isdigit() and 0 <= int(c) <= 255 for c in parts[:3]):
            return QColor(*map(int, parts[:3])).name()

    try:
        cfg.read(file, encoding="utf-8")
        bg = rgb("Colors:Window", "BackgroundNormal")
        fg = rgb("Colors:Window", "ForegroundNormal")
        accent = (
            rgb("General", "AccentColor")
            or rgb("Colors:Selection", "BackgroundNormal")
            or rgb("Colors:Window", "DecorationFocus")
        )
        if bg and fg and accent:
            surface = rgb("Colors:Button", "BackgroundNormal") or mix(bg, fg, 0.08)
            return roles(
                bg,
                fg,
                accent,
                surface_container=surface,
                on_primary=rgb("Colors:Selection", "ForegroundNormal"),
            )
    except (configparser.Error, OSError, ValueError):
        pass
    return None


class Theme(QObject):
    changed = pyqtSignal()

    def __init__(self, parent, choice):
        super().__init__(parent)
        cache = xdg("XDG_CACHE_HOME", ".cache")
        state = xdg("XDG_STATE_HOME", ".local/state")
        self.kde = xdg("XDG_CONFIG_HOME", ".config") / "kdeglobals"
        self.sources = [
            (base / name / "dms-colors.json", state / name / "session.json")
            for name in ("dms", "DankMaterialShell")
            for base in (cache, state)
        ]
        self.choice = choice if choice in OPTIONS else "auto"
        self.colors = self.source = None
        self.watch = QFileSystemWatcher(self)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(180)
        self.timer.timeout.connect(self.refresh)
        self.watch.directoryChanged.connect(self.schedule)
        self.watch.fileChanged.connect(self.schedule)
        parent.installEventFilter(self)
        self.refresh()

    def schedule(self):
        if not self.timer.isActive():
            self.timer.start()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ApplicationPaletteChange:
            self.schedule()
        return False

    def observe(self, files):
        # A rename invalidates a file watch. Its directory catches the replacement.
        paths = set()
        for file in files:
            if file.is_file():
                paths.add(str(file))
            folder = file.parent
            while not folder.is_dir() and folder != folder.parent:
                folder = folder.parent
            if folder != Path.home() and folder != Path("/"):
                paths.add(str(folder))
        current = set(self.watch.files() + self.watch.directories())
        if current - paths:
            self.watch.removePaths(list(current - paths))
        if paths - current:
            self.watch.addPaths(list(paths - current))

    def refresh(self):
        colors, source = None, ""
        if self.choice in MANUAL:
            self.observe([])
            source, bg, fg, accent = MANUAL[self.choice]
            colors = roles(bg, fg, accent)
        else:
            kde = "kde" in os.getenv("XDG_CURRENT_DESKTOP", "").lower()
            use_dms = self.choice == "dms" or (self.choice == "auto" and not kde)
            self.observe(
                [self.kde] + ([f for pair in self.sources for f in pair] if use_dms else [])
            )
            if use_dms:
                for file, session in self.sources:
                    colors = dms_palette(file, session)
                    if colors:
                        source = "DMS"
                        break
                if not colors and self.source == "DMS" and any(f.exists() for f, _ in self.sources):
                    return  # Keep the last complete palette during a partial write.
            if not colors:
                colors = kde_palette(self.kde)
                source = "KDE"
            if not colors:
                p = QApplication.palette()
                colors = roles(
                    p.window().color().name(),
                    p.windowText().color().name(),
                    p.highlight().color().name(),
                    on_primary=p.highlightedText().color().name(),
                )
                source = "Qt"
        if (colors, source) != (self.colors, self.source):
            self.colors, self.source = colors, source
            self.changed.emit()

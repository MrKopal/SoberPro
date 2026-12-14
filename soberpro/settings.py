"""Small, validated JSON configuration and XDG paths."""

from dataclasses import asdict, dataclass, field, fields
import json
import logging
import os
from pathlib import Path
import tempfile

import re
from .library import PRESETS
from .gpu import MODES, PCI


def xdg(variable, fallback):
    value = os.environ.get(variable, "")
    return Path(value) if value and Path(value).is_absolute() else Path.home() / fallback


CONFIG = xdg("XDG_CONFIG_HOME", ".config") / "soberpro"
DATA = xdg("XDG_DATA_HOME", ".local/share") / "soberpro"
STATE = xdg("XDG_STATE_HOME", ".local/state") / "soberpro"


@dataclass
class Settings:
    version: int = 2
    preset: str = "Cross"
    size: int = 40
    opacity: int = 100
    offset_x: int = 0
    offset_y: int = 0
    shortcut: str = "F8"
    quick_shortcut: str = "F9"
    enabled: bool = True
    image: str = ""
    color: str = "#45ff65"
    favorites: list = field(default_factory=list)
    theme: str = "auto"
    auto_hide: bool = False
    auto_switch: bool = False
    tracking: bool = True
    resolve_titles: bool = False
    discord: bool = False
    client_id: str = ""
    share_title: bool = False
    share_art: bool = False
    share_time: bool = False
    gpu_mode: str = "auto"
    gpu_id: str = ""

    @property
    def mode(self):
        return "Enabled" if self.enabled else "Disabled"

    @classmethod
    def from_dict(cls, data):
        result = cls()
        if not isinstance(data, dict):
            raise ValueError("Konfiguracja nie jest obiektem JSON.")
        if data.get("version", 1) not in (1, 2):
            raise ValueError("Nieobsługiwana wersja konfiguracji.")
        for item in fields(cls):
            value = data.get(item.name, getattr(result, item.name))
            if type(value) is type(getattr(result, item.name)):
                setattr(result, item.name, value)
        result.version = 2
        if result.gpu_mode not in MODES:
            result.gpu_mode = "system"
        if not re.fullmatch(PCI + r"/[0-9a-f]{4}:[0-9a-f]{4}", result.gpu_id):
            result.gpu_id = ""
        if result.quick_shortcut.casefold() == result.shortcut.casefold():
            result.quick_shortcut = ""
        if data.get("mode") == "Disabled":
            result.enabled = False
        if result.preset not in PRESETS and result.preset != "PNG":
            result.preset = "Cross"
        if not re.fullmatch(r"#[a-fA-F0-9]{6}", result.color):
            result.color = cls.color
        result.favorites = [name for name in PRESETS if name in result.favorites]
        for name, low, high in (
            ("size", 4, 512),
            ("opacity", 0, 100),
            ("offset_x", -2000, 2000),
            ("offset_y", -2000, 2000),
        ):
            setattr(result, name, max(low, min(high, getattr(result, name))))
        return result


def load(path=None):
    path = path or CONFIG / "config.json"
    try:
        return Settings.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return Settings()
    except (OSError, ValueError) as exc:
        logging.warning("Nie można wczytać konfiguracji: %s", exc)
        # Preserve the original before allowing subsequent autosaves.
        if path.exists():
            backup = path.with_name(path.name + ".invalid")
            if backup.exists():
                backup = path.with_name(path.name + f".invalid.{os.getpid()}")
            try:
                backup.write_bytes(path.read_bytes())
            except OSError:
                raise RuntimeError("Nie można zabezpieczyć uszkodzonej konfiguracji.") from exc
        return Settings()


def save(settings, path=None):
    path = path or CONFIG / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(asdict(settings), stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()

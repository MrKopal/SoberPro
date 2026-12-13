"""One-way import into SoberPro. Leave older preferences, databases and PNGs intact."""

import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path


def config_home():
    base = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    return base if base.is_absolute() else Path.home() / ".config"


def legacy_data(data):
    return [
        config_home() / "sobercrosshair",
        data / "sobercrosshair/assets",
        data / "sobersuite/backups",
        data / "sobersuite/library.sqlite3",
    ]


def copy_new(source, target, *, database=False, content=None):
    """No overwrites, even on a second update or in a concurrent install."""
    if target.exists() or target.is_symlink() or source.is_symlink() or not source.is_file():
        return
    if target.parent.resolve() != target.parent:
        raise RuntimeError(f"Nie można bezpiecznie przenieść danych do {target.parent}")
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent) as temp:
        if database:
            src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
            try:
                dst = sqlite3.connect(temp.name)
                try:
                    src.backup(dst)
                    if dst.execute("PRAGMA quick_check").fetchone() != ("ok",):
                        raise RuntimeError("Nie udało się potwierdzić spójności bazy.")
                finally:
                    dst.close()
            finally:
                src.close()
        elif content is not None:
            temp.write(content)
        else:
            with source.open("rb") as stream:
                shutil.copyfileobj(stream, temp)
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, target)


def migrate(data):
    config, assets, backups, db = legacy_data(data)
    root = data / "soberpro"
    for old, new in ((assets, root / "assets"), (backups, root / "backups")):
        if old.is_dir() and not old.is_symlink():
            for source in old.rglob("*"):
                if source.is_file() and not source.is_symlink():
                    copy_new(source, new / source.relative_to(old))
    copy_new(db, root / "library.sqlite3", database=True)
    path = config / "config.json"
    target = config_home() / "soberpro/config.json"
    if path.is_file() and not path.is_symlink() and not target.exists():
        content = path.read_bytes()
        try:
            settings = json.loads(content)
            image = Path(settings.get("image", ""))
            if image.parent == assets and not image.is_symlink() and image.is_file():
                dest = root / "assets" / image.name
                if dest.is_file() and not dest.is_symlink() and image.read_bytes() == dest.read_bytes():
                    settings["image"] = str(dest)
                    content = json.dumps(settings, indent=2, ensure_ascii=False).encode()
        except (ValueError, TypeError, AttributeError):
            # The normal configuration reader preserves malformed JSON before recovery.
            pass
        copy_new(path, target, content=content)

#!/usr/bin/env python3
"""Remove only unmodified, manifest-owned application files. Keep user data."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


def desktop_asset(data, path):
    """Only our old/new icon names and launcher IDs in the standard XDG directories."""
    return bool(
        (path.parent == data / "icons/hicolor/scalable/apps"
         and re.fullmatch(r"(?:sobercrosshair|soberpro)(?:-[0-9a-f]{12})?\.svg", path.name))
        or (path.parent == data / "applications"
            and path.name in ("soberpro.desktop", "sobercrosshair.desktop", "SoberCrosshair.desktop"))
    )


def refresh_desktop(data):
    # Updating the icon theme's top-level mtime invalidates XDG icon caches.
    theme = data / "icons/hicolor"
    if theme.is_dir() and not theme.is_symlink():
        os.utime(theme)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(data / "applications")], check=False)
    if "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() and shutil.which("kbuildsycoca6"):
        subprocess.run(["kbuildsycoca6"], check=False)


def main():
    value = os.environ.get("XDG_DATA_HOME", "")
    data = Path(value) if value and Path(value).is_absolute() else Path.home() / ".local/share"
    root = data / "soberpro"
    manifest_path = root / "installation.json"
    if not manifest_path.exists():
        print("Nie znaleziono manifestu instalacji.")
        return
    if os.getuid() == 0:
        raise RuntimeError("Uruchom jako zwykły użytkownik, bez sudo.")
    if manifest_path.is_symlink() or root.resolve() != root:
        raise RuntimeError("Nieprawidłowa ścieżka manifestu.")
    manifest = json.loads(manifest_path.read_text())
    remaining = {}
    directories = set()
    for name, digest in manifest["files"].items():
        path = Path(name)
        # A corrupt manifest must not turn this into an arbitrary file remover.
        if path not in (Path.home() / ".local/bin/soberpro", Path.home() / ".local/bin/sobercrosshair", Path.home() / ".local/bin/sobersuite") and not desktop_asset(data, path) and not (
            path.is_relative_to(root / "app") and ".." not in path.parts
        ):
            raise RuntimeError(f"Nieprawidłowa ścieżka w manifeście: {path}")
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink() or path.parent.resolve() != path.parent or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            print("Zachowano zmieniony plik:", path)
            remaining[name] = digest
            continue
        path.unlink()
        if path.parent.is_relative_to(root / "app"):
            directories.add(path.parent)
    for directory in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass
    try:
        (root / "app").rmdir()
    except OSError:
        pass
    if remaining:
        manifest["files"] = remaining
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    else:
        manifest_path.unlink()
    refresh_desktop(data)
    print("Usunięto niezmienione pliki aplikacji. Ustawienia, obrazy i logi zachowano.")
    print("Jeśli ręcznie ustawiono obsługę linków Roblox, wybierz ponownie Sober "
          "w ustawieniach aplikacji domyślnych.")


if __name__ == "__main__":
    main()

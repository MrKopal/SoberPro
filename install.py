#!/usr/bin/env python3
"""SoberPro — instalacja użytkownika na Linuksie, bez sudo."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import tarfile

# The shell launcher uses Python -I. Import helpers only from the installer directory.
SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from migrate import config_home, legacy_data, migrate  # noqa: E402
from uninstall import desktop_asset, refresh_desktop  # noqa: E402


def data_home():
    value = os.environ.get("XDG_DATA_HOME", "")
    return Path(value) if value and Path(value).is_absolute() else Path.home() / ".local/share"


def desktop_quote(value):
    return (
        '"'
        + str(value)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("`", "\\`")
        .replace("$", "\\$")
        .replace("%", "%%")
        + '"'
    )


def check_dependencies(python, *, quiet=False):
    code = """
import sys, ctypes, sqlite3
from pathlib import Path
if sys.version_info < (3, 10):
    sys.exit('Wymagany Python 3.10 lub nowszy')
from PyQt6 import QtCore, QtGui, QtWidgets, QtNetwork, QtSvg
from Xlib import display
from Xlib.ext import shape, randr
plugin = Path(QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.PluginsPath))
ctypes.CDLL(str(plugin / 'platforms/libqxcb.so'))
print(sys.version.split()[0], 'Qt', QtCore.qVersion())
"""
    env = dict(os.environ, QT_QPA_PLATFORM="xcb")
    for key in ("PYTHONHOME", "PYTHONPATH", "PYTHONOPTIMIZE"):
        env.pop(key, None)
    result = subprocess.run(
        [python, "-B", "-c", code], capture_output=True, text=True, timeout=15, env=env
    )
    if result.returncode:
        if quiet:
            return False
        print("Brakuje zależności wybranego interpretera:", python)
        print(result.stderr.strip())
        print("Użyj --isolated lub sprawdź pakiety. Przy konflikcie XBPS przerwij transakcję.")
        print("Fedora: python3-pyqt6 python3-xlib xcb-util-cursor xorg-x11-server-Xwayland flatpak")
        print(
            "Void: python3-pyqt6 python3-pyqt6-gui python3-pyqt6-svg xcb-util-cursor "
            "python3-pyqt6-widgets python3-pyqt6-network python3-xlib "
            "xorg-server-xwayland flatpak"
        )
        return False
    print(python, result.stdout.strip())
    if os.environ.get("DISPLAY"):
        probe = subprocess.run(
            [
                python,
                "-B",
                "-c",
                "from PyQt6.QtWidgets import QApplication; a=QApplication([]); "
                "from Xlib import display; d=display.Display(); "
                "assert a.platformName() == 'xcb' and d.has_extension('SHAPE'); "
                "d.close()",
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        if probe.returncode:
            if quiet:
                return False
            print("Test pluginu Qt xcb nie powiódł się:\n" + probe.stderr[-2000:])
            return False
    else:
        print("Brak DISPLAY: uruchom instalator w sesji graficznej.")
        return False
    return True


def isolated(root):
    base = f"venv-{sys.version_info.major}.{sys.version_info.minor}"
    env_dir = root / (base + "-2.0")
    python = str(env_dir / "bin/python")
    if env_dir.exists():
        return python if Path(python).is_file() and check_dependencies(python) else None
    env_dir.mkdir(parents=True, mode=0o700)
    try:
        create = [sys.executable, "-I", "-m", "venv"]
        if subprocess.run([*create, str(env_dir)]).returncode:
            # Some distributions package pip separately and disable ensurepip.
            subprocess.run([*create, "--without-pip", str(env_dir)], check=True)
            pip = [sys.executable, "-I", "-m", "pip", "--python", python]
        else:
            pip = [python, "-I", "-m", "pip"]
        subprocess.run(
            [
                *pip,
                "install",
                "--only-binary=:all:",
                "PyQt6==6.11.0",
                "PyQt6-Qt6<6.12",
                "python-xlib==0.33",
            ],
            check=True,
        )
        if check_dependencies(python):
            return python
    except (OSError, subprocess.SubprocessError) as exc:
        print("Nie można przygotować środowiska:", exc)
    shutil.rmtree(env_dir, ignore_errors=True)
    return None


def replace(target, content, mode):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", default=sys.executable, help="Interpreter z PyQt6 i python-xlib")
    parser.add_argument("--check", action="store_true", help="Tylko sprawdź zależności")
    parser.add_argument("--auto", action="store_true", help="Użyj zgodnego środowiska lub utwórz venv")
    parser.add_argument(
        "--isolated", action="store_true", help="Lokalny venv z PyPI; awaryjnie wskazany Python"
    )
    args = parser.parse_args()
    if os.getuid() == 0:
        print("Uruchom instalator jako zwykły użytkownik, bez sudo.")
        return 1
    data = data_home()
    root = data / "soberpro"
    old = data / "sobercrosshair"
    # A working X11 connection with SHAPE is what matters, even when the
    # compositor starts XWayland from a directory outside the user's PATH.
    missing = [] if shutil.which("flatpak") else ["flatpak"]
    if missing or not os.getenv("DISPLAY") or not os.getenv("XDG_RUNTIME_DIR"):
        print("Sprawdź DISPLAY i XDG_RUNTIME_DIR w sesji graficznej. Brak programów:", missing)
        return 1
    if sys.version_info < (3, 10):
        print("Uruchom instalator Pythonem 3.10 lub nowszym.")
        return 1
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    info = runtime.lstat()
    if (
        not runtime.is_absolute()
        or not runtime.is_dir()
        or runtime.is_symlink()
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise RuntimeError("XDG_RUNTIME_DIR wymaga prywatnego katalogu sesji (0700).")
    if not args.check:
        for app_id in ("sobercrosshair", "soberpro"):
            if any((runtime / app_id).glob("*.socket")):
                import socket

                for path in (runtime / app_id).glob("*.socket"):
                    with socket.socket(socket.AF_UNIX) as probe:
                        probe.settimeout(0.5)
                        if probe.connect_ex(str(path)) == 0:
                            raise RuntimeError("Zamknij działający panel przed aktualizacją.")
    for name in (
        "__init__",
        "__main__",
        "gpu",
        "launcher",
        "settings",
        "x11",
        "ui",
        "overlay",
        "library",
        "visuals",
        "theme",
        "analytics",
        "control_pages",
        "database",
        "discovery",
        "browser",
        "servers",
        "quick",
        "shortcuts",
        "friends",
        "library_pages",
        "presence",
        "roblox",
        "sober",
        "application",
        "switching",
        "tracking",
        "widgets",
        "workers",
    ):
        source = SOURCE / "soberpro" / (name + ".py")
        if not source.is_file():
            raise RuntimeError(f"Niekompletna paczka: {source}")
    python = None
    if args.auto and not args.check:
        version = f"venv-{sys.version_info.major}.{sys.version_info.minor}"
        candidates = [root / (version + "-2.0") / "bin/python", Path(sys.executable)]
        candidates.extend(old / (version + suffix) / "bin/python" for suffix in ("-1.2", "-1.1"))
        python = next(
            (str(c) for c in candidates if c.is_file() and check_dependencies(str(c), quiet=True)), None
        )
    if not python and (args.isolated or args.auto) and not args.check:
        python = isolated(root)
    if not python:
        python = shutil.which(args.python)
        if not python:
            print("Nie znaleziono interpretera:", args.python)
            return 1
        if not check_dependencies(python):
            return 1
        python = os.path.abspath(python)
    if args.check:
        print("Zależności aplikacji dostępne.")
        return 0
    destination = root / "app"
    manifest_path = root / "installation.json"
    bin_path = Path.home() / ".local/bin/soberpro"
    desktop = data / "applications/soberpro.desktop"
    svg = (SOURCE / "packaging/soberpro.svg").read_bytes()
    # KWin may retain the old desktop icon by name even after replacing the SVG.
    icon_name = "soberpro-" + hashlib.sha256(svg).hexdigest()[:12]
    icon = data / "icons/hicolor/scalable/apps" / (icon_name + ".svg")
    previous = {}
    old_manifest = old / "installation.json"
    upgrading = not manifest_path.exists() and old_manifest.exists()
    prior = old_manifest if upgrading else manifest_path
    if prior.is_symlink() or prior.parent.resolve() != prior.parent:
        raise RuntimeError("Manifest jest dowiązaniem.")
    if prior.exists():
        previous = json.loads(prior.read_text())["files"]
    files = {}
    for source in (SOURCE / "soberpro").glob("*.py"):
        files[destination / "soberpro" / source.name] = source.read_bytes()
    files[destination / "uninstall.py"] = (SOURCE / "uninstall.py").read_bytes()
    files[icon] = svg
    files[destination / "packaging/soberpro.svg"] = files[icon]
    wrapper = (
        "#!/bin/sh\n"
        f"cd {shlex.quote(str(destination))} || exit 1\n"
        "unset PYTHONPATH PYTHONHOME\n"
        f'exec {shlex.quote(python)} -B -m soberpro "$@"\n'
    )
    launchers = [bin_path, bin_path.with_name("sobercrosshair")]
    if str(bin_path.with_name("sobersuite")) in previous:
        launchers.append(bin_path.with_name("sobersuite"))
    for entry in launchers:
        files[entry] = wrapper.encode()
    files[desktop] = (
        "[Desktop Entry]\nType=Application\nName=SoberPro\n"
        "Comment=Gry, serwery, statystyki i ruchomy celownik Sobera\n"
        f"Exec={desktop_quote(bin_path)} show %u\n"
        f"Icon={icon_name}\nStartupWMClass=soberpro\nTerminal=false\nCategories=Game;\n"
        "MimeType=x-scheme-handler/roblox;x-scheme-handler/roblox-player;\n"
        "Actions=launch;quick;\n\n[Desktop Action launch]\nName=Uruchom Roblox\n"
        f"Exec={desktop_quote(bin_path)} launch\n\n"
        "[Desktop Action quick]\nName=SoberPro Quick Overlay\n"
        f"Exec={desktop_quote(bin_path)} quick\n"
    ).encode()
    # Keep existing URI associations and panel pins, without a second menu entry.
    legacy_desktop = desktop.with_name("sobercrosshair.desktop")
    if str(legacy_desktop) in previous:
        files[legacy_desktop] = files[desktop].replace(
            b"Type=Application\n", b"Type=Application\nNoDisplay=true\n"
        )
    # Refuse to overwrite unrelated or locally edited installation files.
    for target in files:
        if target.is_symlink() or target.parent.resolve() != target.parent:
            raise RuntimeError(f"Odmowa nadpisania dowiązania: {target}")
        if target.exists():
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if previous.get(str(target)) != digest:
                raise RuntimeError(
                    f"Plik istnieje i nie jest niezmienionym plikiem instalacji: {target}"
                )
    manifest = {str(t): hashlib.sha256(c).hexdigest() for t, c in files.items()}
    if manifest_path.is_symlink():
        raise RuntimeError("Manifest jest dowiązaniem.")
    files[manifest_path] = (json.dumps({"version": 1, "files": manifest}, indent=2) + "\n").encode()
    retired = [old_manifest] if upgrading else []
    for name, digest in previous.items():
        path = Path(name)
        old_code = upgrading and path.is_relative_to(old / "app") and ".." not in path.parts
        retired_module = path.parent == destination / "soberpro" and path.suffix == ".py"
        if path in files or not (old_code or retired_module or desktop_asset(data, path)) or not path.is_file():
            continue
        if (
            path.is_symlink()
            or path.parent.resolve() != path.parent
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            print("Zachowano zmieniony plik:", path)
            continue
        retired.append(path)
    original = {t: (t.read_bytes(), t.stat().st_mode & 0o777) for t in [*files, *retired] if t.exists()}
    user_files = [
        config_home() / "soberpro",
        root / "assets",
        root / "backups",
        root / "library.sqlite3",
        *legacy_data(data),
    ]
    if original or any(path.exists() for path in user_files):
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=root, prefix="backup-", suffix=".tar.gz", delete=False
        ) as stream:
            with tarfile.open(fileobj=stream, mode="w:gz") as backup:
                for path in [*original, *user_files]:
                    if path.exists():
                        backup.add(path, str(path).lstrip("/"))
            print("Kopia przed aktualizacją:", stream.name)
    if not manifest_path.exists():
        migrate(data)
    written = []
    try:
        for target, content in files.items():
            replace(target, content, 0o755 if target in launchers else 0o644)
            written.append(target)
        for target in retired:
            target.unlink()
            written.append(target)
    except (OSError, KeyboardInterrupt):
        for target in reversed(written):
            if target in original:
                replace(target, *original[target])
            else:
                target.unlink(missing_ok=True)
        raise
    refresh_desktop(data)
    print(f"Zainstalowano. Uruchom SoberPro z menu aplikacji.\nPolecenie: {bin_path}")
    print(f"Deinstalacja: {shlex.quote(python)} {shlex.quote(str(destination / 'uninstall.py'))}")
    print(
        "Domyślna obsługa linków Roblox nie została zmieniona. "
        "Możesz wybrać SoberPro w ustawieniach aplikacji domyślnych."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

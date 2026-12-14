"""Entrypoint, single-instance IPC and small application controller."""

import argparse
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import signal
import stat
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "xcb"

from PyQt6.QtCore import QCoreApplication, QLockFile, QT_VERSION_STR, PYQT_VERSION_STR, QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from . import __version__
from .settings import STATE, load, save


def ipc_path():
    base = os.environ.get("XDG_RUNTIME_DIR", "")
    if not base or not Path(base).is_absolute():
        raise RuntimeError("Brak poprawnego XDG_RUNTIME_DIR w sesji graficznej.")
    root = Path(base)
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError("XDG_RUNTIME_DIR musi należeć do użytkownika i mieć uprawnienia 0700.")
    directory = root / "soberpro"
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError("Niepoprawne uprawnienia katalogu IPC SoberPro.")
    display_id = hashlib.sha256(os.environ.get("DISPLAY", "").encode()).hexdigest()[:12]
    return str(directory / (display_id + ".socket"))


def send_command(path, message):
    socket = QLocalSocket()
    socket.connectToServer(path)
    if not socket.waitForConnected(500):
        return False
    socket.write(json.dumps(message).encode() + b"\n")
    if not socket.waitForBytesWritten(1000):
        return False
    if not socket.waitForReadyRead(2000):
        return False
    return bytes(socket.readAll()).strip() == b"ok"


def diagnose():
    from .x11 import X11
    report = {
        "application": __version__, "python": sys.version.split()[0],
        "qt": QT_VERSION_STR, "pyqt": PYQT_VERSION_STR,
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", ""),
        "session_type": os.environ.get("XDG_SESSION_TYPE", ""),
    }
    try:
        x11 = X11()
        report["compositor"] = x11.compositor()
        report["xwayland_extension"] = "XWAYLAND" in x11.display.list_extensions()
        report["shape"] = x11.display.has_extension("SHAPE")
        report["monitors"] = x11.monitors()
        report["sober_x11_windows"] = [hex(w.xid) for w in x11.games(mapped_only=False)]
        report["active_game"] = bool(x11.active_game())
        x11.close()
    except Exception as exc:
        report["x11_error"] = str(exc)
    print(json.dumps(report, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="SoberPro — Sober i celownik X11/XWayland")
    parser.add_argument("command", nargs="?", default="show",
                        choices=("show", "quick", "launch", "toggle", "mode", "diagnose"))
    parser.add_argument("value", nargs="?", default="")
    args = parser.parse_args()
    if args.command == "show" and args.value:
        args.command = "launch"  # %u from desktop URL handlers
    if args.command == "mode" and args.value not in ("follow", "enabled", "disabled"):
        parser.error("mode wymaga: enabled lub disabled")
    if args.command not in ("launch", "mode") and args.value:
        parser.error("Ta akcja nie przyjmuje dodatkowych argumentów.")
    if args.command == "launch":
        from .launcher import validate_url
        try:
            validate_url(args.value)
        except ValueError as exc:
            parser.error(str(exc))
    if args.command == "diagnose":
        app = QCoreApplication([])
        diagnose()
        return 0
    if not os.environ.get("DISPLAY"):
        print("Brak DISPLAY. Uruchom w sesji Wayland z dostępnym XWayland.", file=sys.stderr)
        return 1
    try:
        path = ipc_path()
    except (OSError, RuntimeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    # Control commands need no display connection and never activate settings.
    if args.command in ("show", "quick", "launch"):
        from PyQt6.QtWidgets import QApplication
        app = QApplication(["soberpro"])
    else:
        app = QCoreApplication([])
    message = {"command": args.command, "value": args.value}
    if send_command(path, message):
        return 0
    if args.command not in ("show", "quick", "launch"):
        print("SoberPro nie działa. Uruchom aplikację z menu.", file=sys.stderr)
        return 1
    lock = QLockFile(path + ".lock")
    lock.setStaleLockTime(0)
    if not lock.tryLock(1500):
        print("Inna instancja uruchamia się lub nie odpowiada.", file=sys.stderr)
        return 1
    QLocalServer.removeServer(path)  # Only after acquiring the process-lifetime lock.
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QGuiApplication
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from .launcher import SessionManager
    from .overlay import Overlay, Renderer, qt_game_rect, read_png
    from .ui import MainWindow
    from .visuals import brand_icon
    from .x11 import X11

    app.setApplicationName("SoberPro")  # Stable WM_CLASS for pinned shortcuts.
    app.setApplicationDisplayName("SoberPro")
    app.setDesktopFileName("soberpro")
    app.setWindowIcon(brand_icon())
    app.setQuitOnLastWindowClosed(False)
    STATE.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(STATE / "application.log", maxBytes=1_000_000,
                                 backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Start %s; Qt %s", __version__, QT_VERSION_STR)
    try:
        settings = load()
        x11 = X11()
        if not x11.display.has_extension("SHAPE"):
            raise RuntimeError("Serwer X11 nie udostępnia SHAPE (click-through).")
    except Exception as exc:
        QMessageBox.critical(None, "SoberPro", str(exc))
        lock.unlock()
        return 1
    renderer = Renderer(settings)
    image_error = ""
    if settings.image:
        try:
            renderer.image = read_png(settings.image)
        except (OSError, ValueError) as exc:
            image_error = str(exc)
            if settings.preset == "PNG":
                settings.preset = "Cross"
    window = MainWindow(settings, renderer)
    overlay = Overlay(settings, renderer, x11)
    launcher = SessionManager(x11, Path(path).with_name("session.lock"))
    launcher.automatic = settings.auto_switch
    launcher.gpu_settings = settings
    launcher.status.connect(window.launch_status.setText)
    def record(message):
        logging.info("%s", message)
        window.events.append(time.strftime("%H:%M:%S ") + message)
        del window.events[:-100]

    # Keep URI data, server identifiers and tickets out of diagnostics.
    launcher.status.connect(lambda _: record(f"event=launcher phase={launcher.phase}"))
    launcher.busy_changed.connect(window.launch_busy)
    launcher.finished.connect(window.launch_finished)
    launcher.game_confirmed.connect(window.game_confirmed)
    window.launch_requested.connect(launcher.start)
    suite = None
    try:
        from .application import SoberPro
        suite = SoberPro(window, launcher)
    except Exception as exc:
        logging.error("event=suite_unavailable kind=%s", type(exc).__name__)
        window.notice.setText("Moduły SoberPro niedostępne. Celownik pozostaje aktywny.")
    if image_error:
        window.launch_status.setText(image_error)
    save_timer = QTimer()
    save_timer.setSingleShot(True)
    save_timer.setInterval(350)

    def persist():
        try:
            save(settings)
        except OSError as exc:
            remember_error("Zapis konfiguracji: " + type(exc).__name__)
            window.launch_status.setText("Nie można zapisać ustawień: " + str(exc))

    def changed():
        overlay.refresh()
        save_timer.start()

    save_timer.timeout.connect(persist)
    window.changed.connect(changed)

    def bind(text):
        try:
            if text:
                from .x11 import parse_shortcut
                if settings.quick_shortcut and parse_shortcut(settings.quick_shortcut)==parse_shortcut(text):
                    raise ValueError("Skrót jest już przypisany do Quick Overlay.")
                x11.bind(text)
            else:
                x11.unbind()
            settings.shortcut = text
            window.shortcut_status.setText(f"Skrót: {text or 'wyłączony'}")
            window.update_controls()
            save_timer.start()
        except ValueError as exc:
            remember_error("Skróty: " + str(exc))
            window.shortcut_status.setText(str(exc))
        except Exception as exc:
            failed("Skróty X11: " + type(exc).__name__)

    window.shortcut_requested.connect(bind)
    x11.shortcut_error.connect(window.shortcut_status.setText)
    x11.shortcut.connect(window.toggle)
    selected = 0

    def select(xid):
        nonlocal selected
        selected = xid
        overlay.set_game(None)

    window.selected_window.connect(select)
    monitors = {}
    games = []
    compositor = "?"
    ticks = 0
    retry_at = 0
    delay = .25
    recoveries = 0
    last_error = "Błąd odczytu PNG" if image_error else "—"

    def remember_error(message):
        nonlocal last_error
        last_error = message
        record(message)

    x11.shortcut_error.connect(remember_error)

    last_state = None

    def diagnostics(focus=False, reason=""):
        nonlocal last_state
        ids = ", ".join(hex(w.xid) for w in games) or "—"
        backend = "XWayland" if x11.xwayland else "X11"
        state = (ids, focus, settings.mode)
        if state != last_state:
            record(f"Sober: {ids}, focus: {'tak' if focus else 'nie'}, {settings.mode}")
            last_state = state
        text = (f"SoberPro {__version__} · {compositor} · {backend}/xcb · Qt {QT_VERSION_STR}\n"
                f"Sober: {ids} · Focus gry: {'tak' if focus else 'nie'}\n"
                f"Tryb: {settings.mode} · Ukrycie: {reason or overlay.reason or '—'}\n"
                f"Ostatni błąd: {last_error}\nPróby naprawy: {recoveries}")
        if window.diagnostic.text() != text:
            window.diagnostic.setText(text)

    def repair(message):
        nonlocal recoveries
        recoveries += 1
        record(message)

    overlay.repaired.connect(repair)

    def failed(message):
        nonlocal retry_at, delay
        retry_at = time.monotonic() + delay
        delay = min(8, delay * 2)
        overlay.set_game(None)
        remember_error(message)
        diagnostics(reason="ponawianie X11")
        window.status.setText("Ponawianie…")

    x11.failure.connect(failed)
    overlay.failure.connect(failed)
    bind(settings.shortcut)
    if suite:
        try:
            from .quick import QuickController
            suite.quick = QuickController(suite)
        except Exception as exc:
            logging.warning("event=quick_unavailable kind=%s",type(exc).__name__)
            suite.notify("Skrót Quick Overlay jest niedostępny.")
    poll = QTimer()
    poll.setInterval(50)

    def tick():
        nonlocal ticks, monitors, retry_at, delay, games, compositor
        if time.monotonic() < retry_at:
            return
        try:
            if retry_at:
                repair("Ponawianie połączeń X11 i skrótów")
                x11.reopen()
                retry_at = 0
                bind(settings.shortcut)
                if retry_at:
                    return
                ticks = 0
            x11.drain()  # Replies may already have buffered events in python-xlib.
            if retry_at:
                return
            ticks += 1
            if ticks % 20 == 1:
                compositor = x11.compositor()
                monitors = x11.monitors()
                games = x11.games(mapped_only=False)
                window.update_windows(games)
            game = x11.active_game(selected)
            if suite and suite.quick:
                suite.quick.sync(game)
            if retry_at:
                return
            rectangle = qt_game_rect(game, monitors, QGuiApplication.screens()) if game else None
            overlay.set_game(rectangle)
            if not retry_at and ticks % 10 == 0:
                overlay.verify()
            if retry_at:
                return
            delay = .25
            diagnostics(bool(game), "geometria monitorów" if game and rectangle is None else "")
            status = ("Wyłączony" if not settings.enabled else "Krycie 0%" if not settings.opacity
                      else "W grze" if game and not overlay.reason else
                      "Gra otwarta" if games else "Gotowy do gry")
            if window.status.text() != status:
                window.status.setText(status)
        except Exception as exc:
            failed("Błąd backendu: " + type(exc).__name__)

    poll.timeout.connect(tick)
    poll.start()
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    sockets = set()

    def dispatch(message):
        command = message.get("command")
        value = message.get("value", "")
        if command == "toggle":
            window.toggle()
        elif command == "mode" and value in ("enabled", "follow", "disabled"):
            window.assign("enabled", value != "disabled")
        elif command == "quick" and suite and suite.quick:
            suite.quick.toggle()
        elif command == "show":
            if window.isMinimized():
                window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
            window.show()
            window.raise_()
            window.activateWindow()
        elif command == "launch" and isinstance(value, str):
            launcher.start(value)
        else:
            raise ValueError("Nieprawidłowa komenda IPC.")

    def accept():
        while server.hasPendingConnections():
            socket = server.nextPendingConnection()
            sockets.add(socket)
            buffer = bytearray()
            timer = QTimer(socket)
            timer.setSingleShot(True)
            timer.timeout.connect(socket.abort)
            timer.start(3000)

            def receive(sock=socket, data=buffer):
                data.extend(bytes(sock.readAll()))
                if len(data) > 40000:
                    sock.abort()
                    return
                if b"\n" not in data:
                    return
                try:
                    decoded = json.loads(bytes(data).split(b"\n", 1)[0])
                    if not isinstance(decoded, dict):
                        raise ValueError()
                    dispatch(decoded)
                    sock.write(b"ok\n")
                except (ValueError, TypeError, RecursionError):
                    sock.write(b"error\n")
                sock.disconnectFromServer()

            def cleanup(sock=socket):
                sockets.discard(sock)
                sock.deleteLater()

            socket.readyRead.connect(receive)
            socket.disconnected.connect(cleanup)
            if socket.bytesAvailable():
                receive()

    server.newConnection.connect(accept)
    if not server.listen(path):
        QMessageBox.critical(window, "SoberPro", "Nie można uruchomić IPC.")
        x11.close()
        lock.unlock()
        return 1

    def shutdown():
        poll.stop()
        launcher.cancel()
        if suite:
            suite.close_services()
        save_timer.stop()
        overlay.set_game(None)
        persist()
        server.close()
        x11.close()
        lock.unlock()

    app.aboutToQuit.connect(shutdown)
    # Closing settings explicitly exits; hiding settings does not.
    def close_settings(event):
        event.accept()
        app.quit()

    window.closeEvent = close_settings
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    if args.command == "quick" and suite and suite.quick:
        QTimer.singleShot(0, suite.quick.toggle)
    else:
        window.show()
    if args.command == "launch":
        QTimer.singleShot(0, lambda: launcher.start(args.value))
    tick()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

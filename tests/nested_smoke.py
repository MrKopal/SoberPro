"""Exercise a fake client with input confined to a disposable labwc session."""

import json
import os
from pathlib import Path
import sys
import subprocess
import traceback
import time
import socket

if os.environ.get("SOBERPRO_NESTED_TEST") != "1":
    raise SystemExit("This test requires an isolated nested session.")
if os.environ.get("DISPLAY") == os.environ.get("SOBERPRO_HOST_DISPLAY"):
    raise SystemExit("Refusing to run on the host X display.")
if (
    not os.environ.get("LABWC_PID")
    or not os.environ.get("WAYLAND_DISPLAY")
    or os.environ["WAYLAND_DISPLAY"] == os.environ.get("SOBER_HOST_WL")
    or "WAYLAND_SOCKET" in os.environ
):
    raise SystemExit("Missing separate labwc socket")

os.environ["QT_QPA_PLATFORM"] = "xcb"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QCursor
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QWidget
from Xlib import X, Xatom
from Xlib.ext import shape

from soberpro.overlay import Overlay, Renderer, qt_game_rect
from soberpro.settings import Settings
from soberpro.x11 import X11

app = QApplication([])
results = {"display": os.environ.get("DISPLAY"), "checks": []}
x11 = X11()
game = QWidget()
presses = []
game.mousePressEvent = lambda event: presses.append(1)
game.setWindowTitle("SoberPro test surface (not Roblox)")
game.resize(640, 480)
x11.window(int(game.winId())).set_wm_class("sober", "org.vinegarhq.Sober")
x11.display.sync()
settings = Settings()
overlay = Overlay(settings, Renderer(settings), x11)
other = QWidget()


def check(condition, name):
    if not condition:
        raise AssertionError(name)
    results["checks"].append(name)


def position_pointer():
    assert os.environ["WAYLAND_DISPLAY"] != os.environ["SOBER_HOST_WL"]
    assert x11.active_game().xid == int(game.winId())
    center = qt_game_rect(x11.active_game(), x11.monitors(), app.screens()).center().toPoint()
    for dx, dy in [(-4000, -4000), (center.x(), center.y())]:
        subprocess.run(["wlrctl", "pointer", "move", str(dx), str(dy)], check=True)
        QTest.qWait(80)
    QTest.qWait(120)
    for _ in range(5):
        delta = center - QCursor.pos()
        if delta.manhattanLength() < 3:
            break
        subprocess.run(["wlrctl", "pointer", "move", str(delta.x()), str(delta.y())], check=True)
        QTest.qWait(100)
    check((QCursor.pos() - center).manhattanLength() < 24, f"pointer {QCursor.pos()} on {center}")


def click_test(count):
    before = len(presses)
    for i in range(count + 1):
        if i:
            subprocess.run(["wlrctl", "pointer", "click"], check=True)
            QTest.qWait(70)
        if i in (0, 1, count):
            center = QCursor.pos()
            native = x11.window(int(overlay.winId()))
            attrs = native.get_attributes()
            results.setdefault("samples", []).append(
                [
                    i,
                    center.x(),
                    center.y(),
                    overlay.x(),
                    overlay.y(),
                    attrs.override_redirect,
                    attrs.map_state,
                    overlay.reason,
                    len(presses),
                    bool(x11.active_game()),
                ]
            )
            image = QImage.fromData(subprocess.check_output(["grim", "-t", "ppm", "-"]))
            check(
                not image.isNull()
                and any(
                    image.pixelColor(center.x() + j, center.y()).green() > 235
                    and image.pixelColor(center.x() + j, center.y()).red() < 140
                    for j in range(6, 19)
                ),
                f"composited pixels after {i} clicks",
            )
    check(len(presses) == before + count, "all presses delivered to client")


def stress(process, duration):
    from soberpro.__main__ import ipc_path

    def panels():
        ids = x11.root.get_full_property(x11.display.intern_atom("_NET_CLIENT_LIST"), 0).value
        return [i for i in ids if x11.window(int(i)).get_wm_name() == "SoberPro"]

    check(not panels(), "hidden GUI absent from labwc client list")

    def mode(value):
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(2)
            s.connect(ipc_path())
            s.sendall(json.dumps({"command": "mode", "value": value}).encode() + b"\n")
            assert s.recv(16).strip() == b"ok"

    def mapped():
        return [
            w
            for w in x11.root.query_tree().children
            if w.get_wm_name() == "SoberPro Overlay"
            and w.get_attributes().map_state == X.IsViewable
        ]

    mode("enabled")

    class ClientWindow(QWidget):
        def mousePressEvent(self, event):
            mouse.append((event.type().name, event.button().name, event.timestamp()))

        def mouseReleaseEvent(self, event):
            releases.append((event.type().name, event.button().name, event.timestamp()))

    for i in range(10):
        mouse = []
        releases = []
        target = ClientWindow()
        target.resize(400 + i * 15, 320)
        x11.window(int(target.winId())).set_wm_class("sober", "org.vinegarhq.Sober")
        x11.display.sync()
        target.show()
        target.activateWindow()
        QTest.qWait(1300 if i == 0 else 300)
        assert x11.active_game() and len(mapped()) == 1, i
        if i < 9:
            target.close()
            QTest.qWait(130)
            assert not mapped()
    check(True, "10 client lifecycles")
    log = Path(os.environ["XDG_STATE_HOME"]) / "soberpro/application.log"
    check("Ponawianie połączeń" in log.read_text(), "observer socket recovery")
    try:
        x11.bind("F8")
        raise AssertionError("F8 missing after reconnect")
    except ValueError:
        check(True, "F8 re-registered after reconnect")
    for expected in [False, True]:
        assert x11.active_game().xid == int(target.winId())
        subprocess.run([os.environ["TEST_F8"]], check=True)
        QTest.qWait(400)
        if bool(mapped()) != expected:
            results["events"] = log.read_text()[-700:]
        check(bool(mapped()) == expected, f"F8 toggled to {expected}")

    def quick_check(closing):
        def key(name):
            subprocess.run([os.environ["TEST_F8"], name], check=True)
            QTest.qWait(550)

        def panel():
            return [
                w
                for w in x11.clients()
                if w.get_wm_name() == "SoberPro Quick Overlay"
                and w.get_attributes().map_state == X.IsViewable
            ]

        def pointer_probe(when):
            mouse.clear()
            releases.clear()
            check(
                x11.root.query_pointer().child.id == int(target.winId()), "pointer target " + when
            )
            observations = []
            for n in range(3):
                subprocess.run(["wlrctl", "pointer", "move", "8", "0"], check=True)
                QTest.qWait(120)
                subprocess.run(["wlrctl", "pointer", "click"], check=True)
                QTest.qWait(180)
                observations.append((len(mouse), str(QCursor.pos()), target.underMouse()))
            results.setdefault("mouse_events", []).append(
                [when, observations, mouse.copy(), releases.copy()]
            )
            # A Qt callback can repeat for the same native timestamp. Verify
            # three distinct presses and all three matching button releases.
            check(
                all(inside for _, pos, inside in observations)
                and len({event[2] for event in mouse}) == len(releases) == 3
                and all(event[1] == "LeftButton" for event in mouse + releases),
                "client pointer input " + when,
            )

        pointer_probe("before " + closing)
        key("F9")
        check(len(panel()) == 1 and not mapped() and not panels(), "F9 opens with main hidden")
        check(x11.display.get_input_focus().focus.id == panel()[0].id, "Quick Overlay focused")
        key(closing)
        check(
            not panel() and bool(mapped()) and x11.active_game() is not None,
            closing + " restores game and crosshair",
        )
        pointer_probe("after " + closing)

    quick_check("F9")
    alternate = QWidget()
    alternate.show()
    alternate.activateWindow()
    QTest.qWait(350)
    check(not mapped(), "focus hides running overlay")
    subprocess.run(["wtype", "-M", "alt", "-k", "Tab", "-m", "alt"], check=True)
    QTest.qWait(450)
    check(bool(mapped()), "Alt+Tab returns to game")
    alternate.close()
    target.showMinimized()
    QTest.qWait(350)
    check(not mapped(), "minimize")
    target.showNormal()
    target.activateWindow()
    target.resize(720, 440)
    QTest.qWait(500)
    rect = x11.active_game()
    win = mapped()[0]
    coord = x11.root.translate_coords(win, 0, 0)
    check(rect.width == 720 and abs(coord.x + 24 - QCursor.pos().x()) < 2, "restore and resize")
    win.unmap()
    x11.display.sync()
    QTest.qWait(950)
    check(len(mapped()) == 1, "external unmap recovery")
    mapped()[0].shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [(0, 0, 20, 20)])
    x11.display.sync()
    QTest.qWait(750)
    check(not mapped()[0].shape_get_rectangles(shape.SK.Input).rectangles, "SHAPE recovery")
    for value in ["disabled", "enabled"] * 30:
        mode(value)
    mode("disabled")
    QTest.qWait(650)
    check(not mapped(), "61 fast switches; Disabled persists")
    target.showFullScreen()
    mode("follow")
    QTest.qWait(400)
    check(len(mapped()) == 1, "fullscreen follow")
    quick_check("Escape")
    if "HEADLESS-1" in x11.monitors():
        subprocess.run(
            ["wlr-randr", "--output", "HEADLESS-1", "--custom-mode", "1024x768"], check=True
        )
        QTest.qWait(1300)
        check(x11.active_game().width == 1024 and len(mapped()) == 1, "1024x768 fullscreen")

    def usage():
        fields = Path(f"/proc/{process.pid}/stat").read_text().split()
        return (int(fields[13]) + int(fields[14])) / os.sysconf("SC_CLK_TCK"), int(fields[23]) * 4

    start = time.monotonic()
    cpu, rss = usage()
    count = 0
    while time.monotonic() - start < duration:
        subprocess.run(
            ["wlrctl", "pointer", "move", str(30 if count % 2 else -30), "0"], check=True
        )
        QTest.qWait(180)
        assert len(mapped()) == 1 and x11.active_game()
        count += 1
    end, last = usage()
    results["usage"] = dict(
        seconds=duration,
        cpu_percent=100 * (end - cpu) / duration,
        rss_start_kib=rss,
        rss_end_kib=last,
        samples=count,
    )
    target.close()
    check(not panels(), "F8 and overlay recovery kept GUI hidden")
    for _ in range(3):
        subprocess.run(
            [sys.executable, "-B", "-m", "soberpro", "show"],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
            timeout=5,
        )
        QTest.qWait(250)
        assert len(panels()) == 1 and process.poll() is None
    check(True, "IPC restores one panel after three launches")


try:
    game.show()
    QTest.qWait(500)
    game.activateWindow()
    QTest.qWait(200)
    active = x11.active_game()
    check(active is not None, "active X11 game identification")
    rectangle = qt_game_rect(active, x11.monitors(), app.screens())
    check(rectangle is not None, "monitor coordinate mapping")
    focus = x11.display.get_input_focus().focus.id
    position_pointer()
    overlay.set_game(rectangle)
    QTest.qWait(200)
    check(overlay.isVisible(), "overlay mapped")
    region = x11.window(int(overlay.winId())).shape_get_rectangles(shape.SK.Input)
    check(not region.rectangles, "empty input shape (click-through)")
    check(x11.display.get_input_focus().focus.id == focus, "overlay does not take focus")
    check(x11.active_game() is not None, "game remains active with overlay")
    check(abs(overlay.x() + overlay.width() / 2 - QCursor.pos().x()) <= 1, "cursor alignment")
    overlay.set_game(rectangle)
    click_test(25)
    game.grabMouse()
    QTest.qWait(120)
    check(
        QWidget.mouseGrabber() == game and x11.active_game() and overlay.isVisible(),
        "Qt client pointer grab preserves focus and Follow Mouse",
    )
    game.releaseMouse()
    position = QCursor.pos()
    overlay.set_game(QRectF(position.x() - 100, position.y() - 100, 200, 200))
    QTest.qWait(50)
    check(
        overlay.isVisible() and overlay.timer.interval() == 8,
        "Follow Mouse uses precise 8 ms timer",
    )
    check(
        abs(overlay.x() + overlay.width() / 2 - QCursor.pos().x()) <= 1,
        "Follow Mouse aligns with QCursor without injected input",
    )
    settings.enabled = False
    overlay.refresh()
    check(not overlay.isVisible() and not overlay.timer.isActive(), "Disabled stops and hides")
    game.showFullScreen()
    QTest.qWait(500)
    active = x11.active_game()
    check(active is not None, "fullscreen game identified")
    settings.enabled = True
    rectangle = qt_game_rect(active, x11.monitors(), app.screens())
    position_pointer()
    overlay.set_game(rectangle)
    QTest.qWait(200)
    check(overlay.isVisible(), "overlay mapped over fullscreen")
    stacking = x11.property(x11.root, "_NET_CLIENT_LIST_STACKING", Xatom.WINDOW)
    if x11.window(int(overlay.winId())).get_attributes().override_redirect:
        check(int(overlay.winId()) not in list(stacking), "unmanaged overlay outside client stack")
    elif stacking is not None:
        stack = list(stacking)
        check(
            stack.index(int(overlay.winId())) > stack.index(int(game.winId())),
            "XWM stacking above fullscreen",
        )
    else:
        results["stacking_note"] = "No EWMH stacking list; visual validation still required."
    click_test(25)
    other.setWindowTitle("Other test application")
    other.show()
    other.activateWindow()
    QTest.qWait(300)
    check(x11.active_game() is None, "other X11 application suppresses game")
    overlay.set_game(None)
    check(not overlay.isVisible(), "focus loss hides overlay")
    game.activateWindow()
    QTest.qWait(200)
    check(x11.active_game() is not None, "game reactivation")
    native_code = (
        "from PyQt6.QtWidgets import QApplication,QWidget; "
        "from PyQt6.QtCore import QTimer; "
        "a=QApplication([]); w=QWidget(); w.setWindowTitle('Native Wayland test'); "
        "w.show(); QTimer.singleShot(1200,a.quit); a.exec()"
    )
    native = subprocess.Popen(
        [sys.executable, "-B", "-c", native_code], env=dict(os.environ, QT_QPA_PLATFORM="wayland")
    )
    try:
        QTest.qWait(700)
        check(native.poll() is None, "native Wayland test window running")
        check(x11.active_game() is None, "native Wayland focus suppresses stale X11 game")
        native.wait(timeout=5)
    finally:
        if native.poll() is None:
            native.terminate()
            native.wait(timeout=3)
    x11.bind("F8")
    check(x11.binding is not None, "F8 passive grab registered")
    # Conflict on a second connection; no key is ever injected.
    second = X11()
    try:
        try:
            second.bind("F8")
            raise AssertionError("conflicting F8 incorrectly accepted")
        except ValueError:
            results["checks"].append("hotkey conflict detected")
    finally:
        second.close()
    x11.unbind()
    check(x11.binding is None, "hotkey released")
    game.close()
    QTest.qWait(100)
    check(not x11.games(), "closed game removed")
    # Full application and IPC, in this nested display and disposable XDG paths.
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "soberpro/config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({"mode": "Disabled", "shortcut": "F8"}))
    duration = int(os.getenv("SOBER_STRESS", "0"))
    entry = [str(Path(__file__).with_name("disconnect.py"))] if duration else ["-m", "soberpro"]
    application = subprocess.Popen(
        [sys.executable, "-B", *entry], cwd=Path(__file__).resolve().parents[1]
    )
    try:
        QTest.qWait(900)
        check(application.poll() is None, "complete GUI starts")
        command = subprocess.run(
            [sys.executable, "-B", "-m", "soberpro", "toggle"],
            cwd=Path(__file__).resolve().parents[1],
            timeout=5,
        )
        check(command.returncode == 0, "CLI reaches existing instance via IPC")
        QTest.qWait(500)
        check(json.loads(config.read_text())["enabled"] is True, "IPC changes mode and autosaves")
        for action, expected in (("toggle", False), ("toggle", True)):
            command = subprocess.run(
                [sys.executable, "-B", "-m", "soberpro", action],
                cwd=Path(__file__).resolve().parents[1],
                timeout=5,
            )
            QTest.qWait(400)
            check(
                command.returncode == 0 and json.loads(config.read_text())["enabled"] == expected,
                f"{action} results in {expected}",
            )
        command = subprocess.run(
            [sys.executable, "-B", "-m", "soberpro", "mode", "disabled"],
            cwd=Path(__file__).resolve().parents[1],
            timeout=5,
        )
        check(command.returncode == 0, "explicit Disabled IPC command")
        if duration:
            stress(application, duration)
            subprocess.run([sys.executable, "-B", "-m", "soberpro", "mode", "disabled"], check=True)
    finally:
        application.terminate()
        application.wait(timeout=5)
    check(json.loads(config.read_text())["enabled"] is False, "graceful exit persists settings")
    results["success"] = True
except Exception:
    results["error"] = traceback.format_exc()
    results["success"] = False
finally:
    overlay.hide()
    other.close()
    game.close()
    x11.close()
    Path(os.environ["SOBERPRO_TEST_RESULT"]).write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
sys.exit(0 if results["success"] else 1)

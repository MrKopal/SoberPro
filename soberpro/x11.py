"""X11 observations and a single passive hotkey; no synthetic input."""

from dataclasses import dataclass
import logging
import os

from PyQt6.QtCore import QObject, QSocketNotifier, pyqtSignal
from Xlib import X, XK, Xatom, display, error
from Xlib.ext import shape
from Xlib.protocol import event as xevent


@dataclass(frozen=True)
class GameWindow:
    xid: int
    title: str
    x: int
    y: int
    width: int
    height: int


def parse_shortcut(text):
    parts = text.strip().split("+")
    modifiers = 0
    masks = {"ctrl": X.ControlMask, "alt": X.Mod1Mask,
             "shift": X.ShiftMask, "super": X.Mod4Mask}
    for part in parts[:-1]:
        if part.lower() not in masks:
            raise ValueError("Modyfikatory: Ctrl, Alt, Shift, Super.")
        modifiers |= masks[part.lower()]
    key = parts[-1]
    aliases = {"Space": "space", "Esc": "Escape", "Enter": "Return",
               "PgUp": "Prior", "PgDown": "Next", "Del": "Delete"}
    key = aliases.get(key, key)
    if len(key) == 1:
        key = key.lower()
    symbol = XK.string_to_keysym(key)
    if not symbol:
        raise ValueError("Nieznany klawisz. Przykłady: F8, Ctrl+F8, Alt+c.")
    if not modifiers and not (key.startswith("F") and key[1:].isdigit()):
        raise ValueError("Bez modyfikatorów użyj klawisza funkcyjnego, np. F8.")
    return symbol, modifiers


class X11(QObject):
    shortcut = pyqtSignal()
    failure = pyqtSignal(str)
    shortcut_error = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.alive = False
        self.binding = None
        self.notifier = None
        self.reopen()

    def reopen(self):
        self.close()
        self.display = display.Display()
        self.root = self.display.screen().root
        self.atoms = {}
        self.binding = None
        self._pressed = False
        self._last_release = -1
        self.alive = True
        self.display.set_error_handler(
            lambda exc, request: logging.debug("Asynchroniczny błąd X11: %s", exc)
        )
        self.notifier = QSocketNotifier(
            self.display.fileno(), QSocketNotifier.Type.Read, self
        )
        self.notifier.activated.connect(self.drain)
        self.xwayland = "XWAYLAND" in self.display.list_extensions()

    def compositor(self):
        if os.getenv("LABWC_PID", "").isdigit():
            return "labwc"
        wm = self.property(self.root, "_NET_SUPPORTING_WM_CHECK", Xatom.WINDOW)
        if wm is not None and len(wm):
            try:
                name = self.property(self.window(wm[0]), "_NET_WM_NAME")
                if isinstance(name, bytes):
                    return name.decode(errors="replace").strip("\0")
            except error.XError:
                pass
        return os.getenv("XDG_CURRENT_DESKTOP") or "?"

    def atom(self, name):
        if name not in self.atoms:
            self.atoms[name] = self.display.intern_atom(name)
        return self.atoms[name]

    def property(self, window, name, kind=X.AnyPropertyType):
        value = window.get_full_property(self.atom(name), kind)
        return value.value if value is not None else None

    def window(self, xid):
        return self.display.create_resource_object("window", int(xid))

    def clients(self):
        values = self.property(self.root, "_NET_CLIENT_LIST", Xatom.WINDOW)
        if values is not None:
            return [self.window(xid) for xid in values]
        # Minimal XWMs may not publish EWMH client lists.
        return self.root.query_tree().children

    def is_game(self, window):
        classes = window.get_wm_class() or ()
        if "org.vinegarhq.Sober" not in classes:
            return False
        types = self.property(window, "_NET_WM_WINDOW_TYPE")
        if types is not None and self.atom("_NET_WM_WINDOW_TYPE_NORMAL") not in types:
            return False
        # Dialogs belonging to the game must not receive the overlay.
        return window.get_wm_transient_for() is None

    def describe(self, window):
        geometry = window.get_geometry()
        position = self.root.translate_coords(window, 0, 0)
        title = self.property(window, "_NET_WM_NAME")
        if isinstance(title, bytes):
            title = title.decode("utf-8", errors="replace")
        return GameWindow(window.id, str(title or ""), position.x, position.y,
                          geometry.width, geometry.height)

    def games(self, mapped_only=True):
        result = []
        for window in self.clients():
            try:
                if not self.is_game(window):
                    continue
                attrs = window.get_attributes()
                if not attrs.override_redirect and (not mapped_only or attrs.map_state == X.IsViewable):
                    result.append(self.describe(window))
            except error.XError:
                continue
        return result

    def request_close(self, xid):
        """ICCCM close request, never XKillClient, WM input or a process signal."""
        try:
            window = self.window(xid)
            delete = self.atom("WM_DELETE_WINDOW")
            if not self.is_game(window) or delete not in (window.get_wm_protocols() or ()):
                return False
            window.send_event(xevent.ClientMessage(
                window=xid, client_type=self.atom("WM_PROTOCOLS"),
                data=(32, [delete, X.CurrentTime, 0, 0, 0])))
            self.display.flush()
            return True
        except (error.XError, error.ConnectionClosedError, OSError):
            return False

    def active_game(self, selected=0):
        """Require BOTH X focus ancestry and EWMH active window, if supplied."""
        try:
            focused = self.display.get_input_focus().focus
            if not hasattr(focused, "id"):
                return None
            active = self.property(self.root, "_NET_ACTIVE_WINDOW", Xatom.WINDOW)
            current = focused
            for _ in range(32):
                if current.id == self.root.id:
                    break
                if (not selected or selected == current.id) and (
                    active is None or (len(active) and int(active[0]) == current.id)
                ) and self.is_game(current):
                    attrs = current.get_attributes()
                    state = self.property(current, "_NET_WM_STATE")
                    if attrs.map_state != X.IsViewable or attrs.override_redirect or (
                        state is not None and self.atom("_NET_WM_STATE_HIDDEN") in state
                    ):
                        return None
                    return self.describe(current)
                current = current.query_tree().parent
                if not hasattr(current, "id"):
                    break
        except error.XError:
            return None
        except (OSError, error.ConnectionClosedError) as exc:
            self.failed(exc)
        return None

    def activate_game(self, xid):
        # EWMH request only. Never force input focus or move the pointer.
        try:
            window = self.window(xid)
            if not self.is_game(window) or window.get_attributes().map_state!=X.IsViewable:
                return
            self.root.send_event(xevent.ClientMessage(window=xid,
                client_type=self.atom("_NET_ACTIVE_WINDOW"),
                data=(32,[1,X.CurrentTime,0,0,0])),
                event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            self.display.flush()
        except (error.XError, error.ConnectionClosedError, OSError):
            return

    def monitors(self):
        try:
            if self.display.has_extension("RANDR"):
                reply = self.root.xrandr_get_monitors(True)
                return {
                    self.display.get_atom_name(m.name):
                    (m.x, m.y, m.width_in_pixels, m.height_in_pixels)
                    for m in reply.monitors
                }
        except (error.XError, AttributeError):
            pass
        return {}

    def make_clickthrough(self, xid):
        if not self.display.has_extension("SHAPE"):
            raise RuntimeError("Brak rozszerzenia X11 SHAPE wymaganego do click-through.")
        window = self.window(xid)
        window.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        self.display.sync()
        region = window.shape_get_rectangles(shape.SK.Input)
        if region.rectangles:
            raise RuntimeError("Nie udało się wyłączyć obszaru wejściowego nakładki.")

    def bind(self, text):
        symbol, modifiers = parse_shortcut(text)
        keycode = self.display.keysym_to_keycode(symbol)
        if not keycode:
            raise ValueError("Klawisz nie występuje w bieżącym układzie klawiatury.")
        ignored = {0, X.LockMask}
        num_lock = self.display.keysym_to_keycode(XK.string_to_keysym("Num_Lock"))
        for index, keycodes in enumerate(self.display.get_modifier_mapping()):
            if num_lock and num_lock in keycodes:
                ignored |= {mask | (1 << index) for mask in tuple(ignored)}
        masks = {modifiers | mask for mask in ignored}
        old = self.binding
        self.unbind()
        errors = []
        for mask in masks:
            self.root.grab_key(keycode, mask, False, X.GrabModeAsync, X.GrabModeAsync,
                               onerror=lambda exc, request: errors.append(exc))
        self.display.sync()
        if errors:
            for mask in masks:
                self.root.ungrab_key(keycode, mask)
            self.display.sync()
            if old:
                try:
                    self.bind(old[2])
                except ValueError:
                    pass
            raise ValueError("Skrót jest zajęty lub XWayland odmówił rejestracji.")
        self.binding = (keycode, masks, text)
        self._pressed = False
        self._last_release = -1

    def unbind(self):
        if self.binding and self.alive:
            for mask in self.binding[1]:
                self.root.ungrab_key(self.binding[0], mask)
            self.display.sync()
        self.binding = None

    def drain(self, *_):
        if not self.alive:
            return
        try:
            events = []
            while self.display.pending_events():
                events.append(self.display.next_event())
            for index, event in enumerate(events):
                if event.type == X.MappingNotify:
                    self.display.refresh_keyboard_mapping(event)
                    if self.binding:
                        text = self.binding[2]
                        try:
                            self.bind(text)
                        except ValueError as exc:
                            self.shortcut_error.emit(str(exc))
                elif self.binding and event.type in (X.KeyPress, X.KeyRelease):
                    if event.detail != self.binding[0]:
                        continue
                    if event.type == X.KeyRelease:
                        # Traditional X autorepeat is a release/press pair with equal time.
                        following = events[index + 1] if index + 1 < len(events) else None
                        if following and following.type == X.KeyPress and (
                            following.detail, following.time
                        ) == (event.detail, event.time):
                            continue
                        self._last_release = event.time
                        self._pressed = False
                    elif not self._pressed:
                        self._pressed = True
                        if event.time != self._last_release:
                            self.shortcut.emit()
        except Exception as exc:
            self.failed(exc)

    def failed(self, exc):
        if self.alive:
            self.alive = False
            self.notifier.setEnabled(False)
            self.failure.emit("X11: " + type(exc).__name__)

    def close(self):
        if self.notifier is None:
            return
        self.notifier.setEnabled(False)
        self.notifier.deleteLater()
        self.notifier = None
        self.alive = False
        self.binding = None
        try:
            self.display.close()
        except (OSError, error.ConnectionClosedError):
            pass

"""Opt-in Discord desktop RPC. A private local socket, no account credentials."""

import json
import os
import re
import struct
import uuid
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtNetwork import QLocalSocket

from .roblox import artwork_url


def activity(settings, game, started):
    payload = {"details": game.title[:100] if settings.share_title else "Roblox"}
    if settings.share_time:
        payload["timestamps"] = {"start": started}
    if settings.share_title and settings.share_art and artwork_url(game.image):
        payload["assets"] = {"large_image": game.image}
    return payload


def endpoint():
    root = Path(os.environ.get("XDG_RUNTIME_DIR", ""))
    if root.is_absolute():
        for directory in (
            root,
            root / "app/com.discordapp.Discord",
            root / "app/dev.vencord.Vesktop",
        ):
            for index in range(10):
                path = directory / f"discord-ipc-{index}"
                if path.is_socket() and path.stat().st_uid == os.getuid():
                    return path
    return None


class Presence(QObject):
    status = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.socket = QLocalSocket(self)
        self.socket.connected.connect(self.handshake)
        self.socket.readyRead.connect(self.receive)
        self.socket.errorOccurred.connect(self.unavailable)
        self.socket.disconnected.connect(self.unavailable)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.unavailable)
        self.desired = None
        self.nonce = ""
        self.buffer = bytearray()

    def unavailable(self):
        if self.desired:
            self.stop()
            self.status.emit("Discord niedostępny lub odrzucił aktywność. Ponowię próbę.")

    def stop(self):
        self.desired = None
        self.timer.stop()
        self.socket.abort()
        self.buffer.clear()

    def sync(self, settings, game, started):
        if (
            not settings.discord
            or not game
            or not re.fullmatch(r"[1-9]\d{15,20}", settings.client_id)
        ):
            self.stop()
            self.status.emit(
                "Wyłączono"
                if not settings.discord
                else (
                    "Podaj Application ID z Discord Developer Portal."
                    if not re.fullmatch(r"[1-9]\d{15,20}", settings.client_id)
                    else "Oczekiwanie na grę"
                )
            )
            return
        desired = (settings.client_id, activity(settings, game, started))
        if self.desired == desired:
            return
        self.stop()
        try:
            path = endpoint()
        except OSError:
            path = None
        if not path:
            self.status.emit("Nie znaleziono gniazda Discord. Ponowię próbę.")
            return
        self.desired = desired
        self.timer.start(6000)
        self.socket.connectToServer(str(path))

    def send(self, op, body):
        raw = json.dumps(body).encode()
        self.socket.write(struct.pack("<II", op, len(raw)) + raw)

    def handshake(self):
        if self.desired:
            self.send(0, {"v": 1, "client_id": self.desired[0]})

    def receive(self):
        self.buffer.extend(bytes(self.socket.readAll()))
        while self.desired and len(self.buffer) >= 8:
            op, size = struct.unpack_from("<II", self.buffer)
            if size > 65536 or op == 2:
                return self.unavailable()
            if len(self.buffer) < 8 + size:
                return
            raw = self.buffer[8 : 8 + size]
            del self.buffer[: 8 + size]
            try:
                reply = json.loads(raw)
            except (ValueError, RecursionError):
                return self.unavailable()
            if op == 3:
                self.send(4, reply)
            elif not isinstance(reply, dict) or reply.get("evt") == "ERROR":
                return self.unavailable()
            elif reply.get("evt") == "READY":
                self.nonce = str(uuid.uuid4())
                self.send(
                    1,
                    {
                        "cmd": "SET_ACTIVITY",
                        "nonce": self.nonce,
                        "args": {"pid": os.getpid(), "activity": self.desired[1]},
                    },
                )
            elif reply.get("nonce") == self.nonce and reply.get("cmd") == "SET_ACTIVITY":
                self.timer.stop()
                self.status.emit("Discord potwierdził aktywność")

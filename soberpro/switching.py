"""Existing-session backend for Linux. Only observe processes, never signal them."""

import os
import select
from dataclasses import dataclass
from typing import Protocol

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer


@dataclass(frozen=True)
class Instance:
    identifier: str
    wrapper: int
    sandbox: int

    @classmethod
    def parse(cls, row):
        if len(row) != 4 or not all(p.isascii() and p.isdecimal() for p in row[1:]):
            raise ValueError("Incomplete Flatpak instance")
        if min(int(row[2]), int(row[3])) <= 1:
            raise ValueError("Invalid process")
        return cls(row[1], int(row[2]), int(row[3]))


@dataclass(frozen=True)
class Request:
    uri: str
    arguments: tuple[str, ...]
    place: int | None = None
    job: str | None = None


class Backend(Protocol):
    """A future documented Open transport must report delivery separately from a join."""

    requires_restart: bool

    def begin(self, request: Request, instance: Instance, xid: int, ready, failed) -> None: ...
    def cancel(self) -> None: ...


class ExitWatch(QObject):
    """Linux pidfds refer to specific processes even if their PID gets reused."""

    def __init__(self, instance, ready, parent):
        super().__init__(parent)
        self.ready = ready
        self.notifiers = {}
        try:
            for pid in {instance.wrapper, instance.sandbox}:
                fd = os.pidfd_open(pid)
                try:
                    watch = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
                except Exception:
                    os.close(fd)
                    raise
                self.notifiers[fd] = watch
                watch.activated.connect(self.check)
        except (OSError, AttributeError, OverflowError):
            self.close()
            raise

    def check(self, *_):
        poller = select.poll()
        for fd in self.notifiers:
            poller.register(fd, select.POLLIN)
        for fd, flags in poller.poll(0):
            if flags & (select.POLLIN | select.POLLHUP):
                self.release(fd)
        if not self.notifiers and self.ready:
            callback, self.ready = self.ready, None
            callback()

    def release(self, fd):
        watch = self.notifiers.pop(fd)
        watch.setEnabled(False)
        watch.deleteLater()
        os.close(fd)

    def close(self):
        self.ready = None
        for fd in list(self.notifiers):
            self.release(fd)
        self.deleteLater()


class RestartBackend(QObject):
    """Ask the application's single verified X11 window to close and await both exits."""

    requires_restart = True

    def __init__(self, x11, parent):
        super().__init__(parent)
        self.x11 = x11
        self.watch = None
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.expired)

    def begin(self, request, instance, xid, ready, failed):
        self.failed = failed
        try:
            self.watch = ExitWatch(instance, ready, self)
            if not self.x11.request_close(xid):
                failed("Okno Sobera nie obsługuje zwykłego zamknięcia. Zamknij je ręcznie.")
                return
        except (OSError, AttributeError, OverflowError, RuntimeError):
            failed("Nie można bezpiecznie monitorować lub zamknąć Sobera. Zamknij go ręcznie.")
            return
        self.timeout.start(20000)
        self.watch.check()

    def expired(self):
        self.failed("Sober nie zakończył pracy w ciągu 20 s. Nie wymuszono zamknięcia.")

    def cancel(self):
        self.timeout.stop()
        if self.watch:
            self.watch.close()
            self.watch = None

"""Bounded network workers. Only the GUI owner dispatches callbacks."""

import logging

from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, pyqtSignal, pyqtSlot

from .roblox import ApiError


class Job(QRunnable):
    def __init__(self, queue, key, work):
        super().__init__()
        self.queue, self.key, self.work = queue, key, work

    def run(self):
        try:
            result, error = self.work(), ""
        except (ApiError, ValueError) as exc:
            result, error = (
                None,
                str(exc) if isinstance(exc, ApiError) else "Sprawdź adres lub ID gry.",
            )
        except Exception as exc:  # noqa: BLE001 - contain optional service failures at the Qt boundary
            logging.getLogger(__name__).warning("event=worker_failed kind=%s", type(exc).__name__)
            result, error = None, "Nie udało się wykonać operacji."
        self.queue.done.emit(self.key, result, error)


class Workers(QObject):
    done = pyqtSignal(int, object, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(4)
        self.pending = {}
        self.serial = 0
        self.done.connect(self.deliver, Qt.ConnectionType.QueuedConnection)

    def submit(self, work, callback, priority=1):
        self.serial += 1
        self.pending[self.serial] = callback
        self.pool.start(Job(self, self.serial, work), priority)

    @pyqtSlot(int, object, str)
    def deliver(self, key, result, error):
        callback = self.pending.pop(key, None)
        if callback:
            try:
                callback(result, error)
            except Exception as exc:  # noqa: BLE001 - contain optional service failures at the Qt boundary
                logging.getLogger(__name__).warning(
                    "event=callback_failed kind=%s", type(exc).__name__
                )
                self.parent().notify("Nie udało się przetworzyć danych.")

    def close(self):
        self.pending.clear()
        self.pool.clear()

"""Asynchronous Flatpak launcher. Permissions apply only to this invocation."""

import os
import re
import shutil
import subprocess
import time
from urllib.parse import urlsplit

from PyQt6.QtCore import (
    QLockFile,
    QObject,
    QProcess,
    QProcessEnvironment,
    QTimer,
    pyqtSignal,
)

from . import gpu
from .switching import Backend, Instance, Request, RestartBackend

PS = ["ps", "--columns=application,instance,pid,child-pid"]
APP_ID = "org.vinegarhq.Sober"


def validate_url(url):
    if not url:
        return ""
    if len(url) > 32768 or any(ord(char) < 32 for char in url):
        raise ValueError("Nieprawidłowy link Roblox.")
    if urlsplit(url).scheme.lower() not in ("roblox", "roblox-player"):
        raise ValueError("Obsługiwane są linki roblox: i roblox-player:, nie adresy stron HTTPS.")
    return url


def launch_arguments(url="", installation=""):
    args = ["run"]
    if installation == "user":
        args.append("--user")
    elif installation == "system":
        args.append("--system")
    elif installation:
        args.append("--installation=" + installation)
    args += ["--socket=x11", "--nosocket=wayland"]
    if url:
        validate_url(url)
        args += ["--file-forwarding", APP_ID, "--", "@@u", url, "@@"]
    else:
        args.append(APP_ID)
    return args


class SessionManager(QObject):
    """Single owner of launch, graceful switching, cancellation and target confirmation."""

    progress = pyqtSignal(str)
    dispatched = pyqtSignal()
    consent_requested = pyqtSignal(str)
    status = pyqtSignal(str)
    finished = pyqtSignal(bool)
    game_confirmed = pyqtSignal()
    busy_changed = pyqtSignal(bool)

    def __init__(self, x11, lock_path=None, backend: Backend | None = None):
        super().__init__()
        self.gpu_settings = None
        self.gpu_plan = gpu.Plan("Wybór systemu")
        self.probed = False
        self.last_gpu = "Brak próby uruchomienia"
        self.gpu_pid = None
        self.probe_pid = None
        self.last_plan = None
        self.gpu_env = ()
        self.x11 = x11
        self.backend = backend or RestartBackend(x11, self)
        self.lock = QLockFile(str(lock_path)) if lock_path else None
        if self.lock:
            self.lock.setStaleLockTime(0)
        self.automatic = False
        self.can_observe = False
        self.generation = 0
        self.request = self.previous = None
        self.phase = "idle"
        self.timing = {}
        self.internal = False
        self.config = False
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.update_progress)
        self.message = ""
        self.status.connect(self.describe)
        self.busy = False
        self.url = ""
        self.installation = ""
        self.multiple_installations = False
        self.remaining = 0
        self.child = None
        self.children = []
        self.reaper = QTimer(self)
        self.reaper.setInterval(3000)
        self.reaper.timeout.connect(self.reap)
        self.deadline = 0
        self.rechecks = 0
        self.wait_timer = QTimer(self)
        self.wait_timer.setInterval(500)
        self.wait_timer.timeout.connect(self.verify)

    def reap(self):
        self.children = [p for p in self.children if p.poll() is None]
        if not self.children:
            self.reaper.stop()

    def describe(self, text):
        self.message = text
        self.update_progress()

    def update_progress(self):
        if not self.busy:
            self.progress.emit("")
            return
        now = time.monotonic()
        metrics = self.summary()
        if self.phase in ("closing", "starting", "connecting"):
            metrics += f"   ·   {now - self.stage_start:.1f} s"
        self.progress.emit(self.message + ("\n" + metrics.strip(" ·") if metrics else ""))

    def summary(self):
        return "   ·   ".join(f"{key} {value:.2f} s" for key, value in self.timing.items())

    def stage(self, name, message):
        self.stage_start = time.monotonic()
        self.phase = name
        self.status.emit(message)

    def done(self, message, success=False):
        self.generation += 1
        self.backend.cancel()
        self.wait_timer.stop()
        self.clock.stop()
        self.busy = False
        self.url = ""
        self.child = None
        self.request = self.previous = None
        self.phase = "idle"
        if self.lock and self.lock.isLocked():
            self.lock.unlock()
        self.busy_changed.emit(False)
        self.status.emit(message + ("   ·   " + self.summary() if self.timing else ""))
        self.finished.emit(success)

    def cancel(self):
        if self.busy:
            self.done("Anulowano. Wysłanego już zamknięcia ani startu nie można cofnąć.")

    def guarded(self, callback):
        generation = self.generation

        def invoke(*args):
            if generation == self.generation:
                callback(*args)

        return invoke

    def inspect(self):
        self.query(PS, self.guarded(self.instances))

    def query(self, arguments, callback):
        process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        process.setProcessEnvironment(env)
        if self.phase == "gpu" and arguments[0] == "run":
            # QProcess.processId() is already zero by the finished signal.
            def remember_probe():
                self.probe_pid = process.processId()

            process.started.connect(self.guarded(remember_probe))
        timer = QTimer(process)
        timer.setSingleShot(True)
        output = bytearray()
        completed = False

        def finish(code):
            nonlocal completed
            if completed:
                return
            completed = True
            timer.stop()
            output.extend(bytes(process.readAllStandardOutput()))
            callback(code, output.decode("utf-8", errors="replace"))
            process.deleteLater()

        def timeout():
            process.kill()  # Only our short-lived metadata query, never Sober.
            finish(-1)

        process.readyReadStandardOutput.connect(
            lambda: output.extend(bytes(process.readAllStandardOutput()))
        )
        process.finished.connect(lambda code, _status: finish(code))
        process.errorOccurred.connect(
            lambda _error: (
                finish(-1) if process.state() == QProcess.ProcessState.NotRunning else None
            )
        )
        timer.timeout.connect(timeout)
        timer.start(8000)
        process.start("flatpak", arguments)

    def start(self, url="", *, internal=False, config=False):
        if self.busy:
            self.update_progress()
            return
        self.timing = {}
        self.config = config
        self.internal = internal
        self.generation += 1
        try:
            self.url = validate_url(url)
        except ValueError as exc:
            self.status.emit(str(exc))
            return
        if not shutil.which("flatpak"):
            self.done("Brak Flatpaka. Zainstaluj pakiet flatpak.")
            return
        if not os.environ.get("DISPLAY") or not self.x11.alive:
            self.done("Brak połączenia DISPLAY/X11. Uruchom aplikację w sesji z XWayland.")
            return
        if not self.x11.xwayland and os.getenv("XDG_SESSION_TYPE") != "x11":
            self.done("Ten serwer X11 nie potwierdza rozszerzenia XWAYLAND. Start wstrzymany.")
            return
        if self.lock and not self.lock.tryLock(0):
            self.done("Inne okno SoberPro już przełącza grę.")
            return
        self.busy = True
        self.phase = "checking"
        self.clock.start(200)
        self.rechecks = 0
        self.busy_changed.emit(True)
        self.status.emit("Sprawdzanie instalacji Sobera…")
        self.query(
            ["list", "--app", "--columns=application,installation"], self.guarded(self.installed)
        )

    def installed(self, code, output):
        if code:
            self.done("Nie można odczytać instalacji Flatpaka (błąd lub przekroczony czas).")
            return
        installations = []
        for line in output.splitlines():
            columns = line.split("\t")
            if columns[0].strip() == APP_ID and len(columns) >= 2:
                installations.append(columns[1].strip())
        if not installations:
            self.done("Sober nie jest zainstalowany. Zainstaluj org.vinegarhq.Sober z Flathub.")
            return
        self.installation = "user" if "user" in installations else installations[0]
        self.multiple_installations = len(installations) > 1
        # Prepare once, before showing consent or closing any window.
        arguments = launch_arguments(
            self.url, self.installation if self.multiple_installations else ""
        )
        if self.config:
            arguments = ["run", APP_ID, "config"]
        match = re.fullmatch(
            r"roblox://experiences/start\?placeId=([0-9]+)(?:&gameInstanceId=([^&]+))?", self.url
        )
        place = job = None
        if match:
            from .roblox import job_id, number

            try:
                place = number(match[1])
                job = job_id(match[2]) if match[2] is not None else None
            except ValueError:
                self.done("Nieprawidłowy cel. Sober pozostaje otwarty.")
                return
        elif self.internal:
            self.done("Nieprawidłowy adres serwera. Sober pozostaje otwarty.")
            return
        self.gpu_plan = gpu.Plan("Wybór systemu")
        self.probed = False
        self.probe_pid = None
        if self.gpu_settings and not self.config and self.gpu_settings.gpu_mode != "system":
            try:
                self.gpu_plan = gpu.preference(self.gpu_settings, gpu.detect())
            except (OSError, ValueError, RuntimeError):
                self.gpu_plan = gpu.Plan("Błąd wykrywania · wybór systemu")
        self.request = Request(self.url, tuple(arguments), place, job)
        self.inspect()

    def instances(self, code, output):
        if code:
            self.done("Nie można sprawdzić istniejących instancji Sobera. Start wstrzymany.")
            return
        rows = [
            line.split("\t")
            for line in output.splitlines()
            if line.split("\t")[0].strip() == APP_ID
        ]
        if len(rows) > 1:
            self.done(
                "Wykryto kilka instancji Sobera. Zamknij dodatkowe instancje i spróbuj ponownie."
            )
            return
        try:
            windows = self.x11.games(mapped_only=False)
        except Exception:
            self.done("Nie można odczytać okien X11. Spróbuj ponownie.")
            return
        if self.phase == "gpu":
            self.reap()
            if windows or self.children or not self.x11.alive:
                self.done("Nie potwierdzono wolnej sesji po sprawdzeniu GPU.")
                return
            if rows:
                # The shell has exited, but Flatpak can retain its record for
                # seconds. Wait for disappearance. Never ignore an active row.
                if not self.probe_pid or len(rows[0]) < 3 or rows[0][2].strip() != str(self.probe_pid):
                    self.done("Podczas testu GPU pojawiła się inna instancja Sobera. Start wstrzymany.")
                elif time.monotonic() >= self.deadline:
                    self.done("Flatpak nadal pokazuje test GPU. Spróbuj ponownie lub wybierz tryb systemowy.")
                else:
                    QTimer.singleShot(150, self.guarded(self.inspect))
                return
            self.spawn()
            return
        if self.phase == "exited":
            # Both pidfds fired. A new instance/window is never the one that was authorised.
            if rows and (len(rows[0]) < 2 or rows[0][1] != self.previous.identifier):
                self.done("Uruchomiono inną instancję Sobera. Przerwano przełączanie.")
                return
            self.reap()
            if rows or windows or self.children:
                if time.monotonic() >= self.deadline:
                    self.done(
                        "Nie potwierdzono zamknięcia Sobera. Nie uruchomiono drugiej instancji."
                    )
                else:
                    QTimer.singleShot(100, self.guarded(self.inspect))
                return
            if not self.x11.alive:
                self.done("Utracono połączenie X11. Nie uruchomiono gry.")
                return
            self.spawn()
            return
        if self.phase == "authorised":
            try:
                current = Instance.parse(rows[0]) if rows else None
            except ValueError:
                current = None
            if (
                current != self.previous
                or len(windows) != 1
                or windows[0].xid != self.xid
                or not self.x11.alive
            ):
                self.done("Zmieniła się instancja lub okno Sobera. Spróbuj ponownie.")
                return
            self.switch()
            return
        if self.busy and bool(rows) != bool(windows) and self.rechecks < 6:
            self.rechecks += 1
            self.status.emit("Oczekiwanie na okno lub zakończenie poprzedniej instancji…")
            QTimer.singleShot(500, self.guarded(self.inspect))
            return
        if not rows:
            self.reap()
            if windows or self.children:
                self.done("Nie potwierdzono zakończenia poprzedniej instancji. Spróbuj ponownie.")
            else:
                self.spawn()
            return
        if self.config:
            self.done("Zamknij Sober przed otwarciem jego ustawień.")
            return
        if not windows:
            self.done(
                "Sober już działa poza tym ekranem X11 lub jeszcze startuje. Zamknij Sober i spróbuj ponownie."
            )
            return
        if not self.url:
            self.done(
                "Potwierdzono istniejące okno Sobera w X11/XWayland. Dołączono nakładkę.", True
            )
            self.game_confirmed.emit()
            return
        if self.multiple_installations or len(windows) != 1:
            self.done("Niejednoznaczna instalacja lub okno Sobera. Start wstrzymany.")
            return
        try:
            self.previous = Instance.parse(rows[0])
            self.xid = windows[0].xid
        except (ValueError, AttributeError):
            self.done("Nie można potwierdzić tożsamości Sobera. Zamknij Sober ręcznie.")
            return
        if not self.backend.requires_restart or (
            self.automatic and self.internal and self.request.job
        ):
            self.authorise(True)
        elif self.receivers(self.consent_requested):
            self.stage("consent", "Oczekiwanie na zgodę na ponowne uruchomienie Sobera.")
            target = f"Miejsce {self.request.place}" if self.request.place else "Link Roblox"
            if self.request.job:
                target += "   ·   Wybrany serwer"
            self.consent_requested.emit(target)
        else:
            self.done("Zamknij Sober przed otwarciem nowego linku.")

    def authorise(self, accepted):
        if not self.busy or self.phase not in ("checking", "consent"):
            return
        if not accepted:
            self.done("Anulowano. Bieżąca gra pozostaje otwarta.")
            return
        self.phase = "authorised"
        self.inspect()

    def switch(self):
        if self.backend.requires_restart:
            self.stage("closing", "Zamykanie Sobera… Czekam na zakończenie obu procesów.")
            ready = self.exited
        else:
            self.stage("forwarding", "Przekazuję link do działającej gry…")
            ready = self.forwarded
        self.backend.begin(
            self.request, self.previous, self.xid, self.guarded(ready), self.guarded(self.done)
        )

    def exited(self):
        self.timing["Zamykanie"] = time.monotonic() - self.stage_start
        self.backend.cancel()
        self.deadline = time.monotonic() + 4
        self.stage("exited", "Potwierdzam zakończenie instancji Flatpak…")
        self.inspect()

    def forwarded(self):
        self.dispatched.emit()
        if self.request.job and self.can_observe:
            self.connecting()
        else:
            self.done("Przekazano prośbę do istniejącej instancji. Sprawdź wynik w grze.", True)

    def gpu_checked(self, code, output):
        self.probed = True
        if code or output.strip() != "GPU_OK":
            self.gpu_plan = gpu.Plan(self.gpu_plan.status + " · test Flatpak nieudany · wybór systemu")
        self.deadline = time.monotonic() + 10
        self.stage("gpu", "Czekam na zakończenie sesji testowej GPU w Flatpaku…")
        # A different client may have appeared during the sandbox check.
        self.inspect()

    def spawn(self):
        plan = self.gpu_plan
        # Reuse only the identical plan of the game we just verified and closed.
        reuse = (self.phase == "exited" and self.previous and
                 self.previous.wrapper == self.gpu_pid and plan == self.last_plan)
        if plan.env and not self.probed and not reuse:
            self.stage("gpu", "Sprawdzanie sterownika i zmiennych w piaskownicy Sobera…")
            base = launch_arguments("", self.installation if self.multiple_installations else "")
            self.query(gpu.probe_arguments(plan, base), self.guarded(self.gpu_checked))
            return
        self.stage("starting", "Uruchamianie Sobera…")
        args = self.request.arguments if self.request else launch_arguments(self.url)
        # A detached process survives closing the settings application.
        # Do not inherit output: Roblox links may contain authentication tickets.
        try:
            self.child = subprocess.Popen(
                ["flatpak", *plan.arguments(args)],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            self.done("Nie udało się uruchomić Flatpaka.")
            return
        if not self.config:
            self.gpu_pid = self.child.pid
            self.gpu_env = plan.env
            self.last_plan = plan
            self.last_gpu = plan.status + (" · test Flatpak OK" if plan.env else "")
        self.children.append(self.child)
        self.reaper.start()
        self.url = ""
        self.deadline = time.monotonic() + 60
        self.remaining = 120
        self.wait_timer.start()
        if not self.config:
            self.dispatched.emit()
        self.verify()

    def verify(self):
        if self.phase == "connecting":
            if time.monotonic() >= self.deadline:
                self.done("Brak potwierdzenia docelowego serwera w logu Sobera.")
            elif self.child and self.child.poll() is not None:
                self.done("Sober zamknął się przed potwierdzeniem połączenia. Odśwież listę serwerów.")
            return
        if self.config:
            result = self.child.poll()
            if result is not None:
                self.done(
                    "Zamknięto ustawienia Sobera."
                    if not result
                    else "Nie można otworzyć ustawień Sobera.",
                    result == 0,
                )
            return
        try:
            windows = self.x11.games() if self.x11.alive else []
        except Exception:
            windows = []
        if windows:
            if self.phase == "starting":
                self.timing["Start"] = time.monotonic() - self.stage_start
            self.connecting()
            self.game_confirmed.emit()
            return
        self.remaining -= 1
        if self.child and self.child.poll() not in (None, 0):
            hint = " Sprawdź tryb Domyślny systemu w ustawieniach GPU." if self.gpu_plan.env else ""
            self.done(f"Flatpak zakończył start błędem ({self.child.returncode}). Brak okna X11." + hint)
        elif self.remaining <= 0 or (self.deadline and time.monotonic() >= self.deadline):
            self.done(
                "Po 60 s nie znaleziono okna Sobera X11. Backend niepotwierdzony. "
                "Sprawdź, czy Sober nie pokazuje konfiguracji lub błędu uruchomienia."
            )

    def connecting(self):
        if not (self.request and self.request.place and self.can_observe):
            self.done("Potwierdzono okno Sobera. Sprawdź wynik w grze.", not (self.request and self.request.uri))
            return
        self.stage(
            "connecting", "Łączenie z grą… Czekam na potwierdzenie serwera."
        )
        self.deadline = time.monotonic() + 90
        self.wait_timer.start()

    def observed(self, visit, wrapper=None):
        if self.phase != "connecting" or not visit:
            return
        # A newly started process must own this observation, even on a same-job rejoin.
        if self.child and (wrapper is None or str(self.child.pid) != str(wrapper)):
            return
        self.timing["Połączenie"] = time.monotonic() - self.stage_start
        if visit.place == self.request.place and (not self.request.job or visit.job == self.request.job):
            self.done("Potwierdzono serwer docelowy." if self.request.job else "Połączono z grą.", True)
        else:
            self.done("Połączenie z innym serwerem. Roblox nie potwierdził wybranego celu.")


# Preserve imports and CLI consumers of the former 1.x launcher.
Launcher = SessionManager

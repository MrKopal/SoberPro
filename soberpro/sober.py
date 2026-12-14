"""Flatpak status and local, reversible configuration operations."""

import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

from .launcher import APP_ID
from .settings import xdg
from .tracking import LogReader


def query(*args):
    return subprocess.run(
        ["flatpak", *args],
        check=True,
        timeout=4,
        capture_output=True,
        text=True,
        env=dict(os.environ, LC_ALL="C"),
    ).stdout


def instances():
    return [
        parts
        for line in query("ps", "--columns=application,instance,pid").splitlines()
        if (parts := line.split("\t")) and parts[0].strip() == APP_ID
    ]


def start_time(pid):
    # /proc starttime is monotonic ticks since boot. Exclude stale log files on a fresh launch.
    if not pid.isdecimal():
        return time.time()
    stats = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    boot = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME)
    return int(boot + int(stats[19]) / os.sysconf("SC_CLK_TCK")) - 1


class Monitor:
    def __init__(self, logs):
        self.logs = logs
        self.reader = LogReader()
        self.instance = None
        self.checked = 0
        self.installed = None

    def poll(self):
        running = instances()
        if not self.checked or time.monotonic() - self.checked > 60:
            self.installed = APP_ID in query("list", "--app", "--columns=application").splitlines()
            self.checked = time.monotonic()
        instance = running[0] if len(running) == 1 else None
        if instance and (len(instance) < 3 or not instance[2].strip().isdecimal()):
            instance = None
        if instance != self.instance:
            self.reader = LogReader()
            if instance:
                try:
                    self.since = start_time(instance[2].strip())
                except (FileNotFoundError, ProcessLookupError):
                    # Flatpak may still list a completed GPU probe or a closing game.
                    instance = None
            self.instance = instance
        visit = self.reader.poll(self.logs, self.since) if instance else None
        return self.installed or bool(running), len(running), visit


# Only display documented boolean options. Preserve all original bytes on backup.
OPTIONS = (
    "close_on_leave",
    "enable_gamemode",
    "enable_hidpi",
    "enable_mobile_home_screen",
    "discord_rpc_enabled",
    "use_opengl",
)


def parse_config(data):
    # Sober writes JSON with standalone // warning lines.
    parsed = json.loads(re.sub(r"(?m)^[ \t]*//.*$", "", data.decode("utf-8-sig")))
    if not isinstance(parsed, dict):
        raise ValueError("config")  # noqa: TRY004 - same invalid document error as json.loads
    return parsed


class Control:
    def __init__(self, root=None, backups=None):
        base = root or Path.home() / ".var/app" / APP_ID
        self.file = base / "config/sober/config.json"
        self.logs = base / "data/sober/sober_logs"
        self.backups = backups or xdg("XDG_DATA_HOME", ".local/share") / "soberpro/backups"

    @staticmethod
    def read(path):
        if (
            path.is_symlink()
            or path.parent.resolve() != path.parent
            or not path.is_file()
            or path.stat().st_size > 2**20
        ):
            raise OSError("config")
        return path.read_bytes()

    def inspect(self):
        config = parse_config(self.read(self.file))
        return {k: config[k] for k in OPTIONS if type(config.get(k)) is bool}

    def backup(self):
        raw = self.read(self.file)
        self.backups.mkdir(parents=True, mode=0o700, exist_ok=True)
        if self.backups.resolve() != self.backups:
            raise OSError("backup")
        prefix = datetime.now().strftime("sober-%Y-%m-%d_%H-%M-%S-")
        with tempfile.NamedTemporaryFile(
            dir=self.backups, prefix=prefix, suffix=".json", delete=False
        ) as copy:
            copy.write(raw)
            copy.flush()
            os.fsync(copy.fileno())
            return Path(copy.name)

    def restore(self, source):
        if source.parent != self.backups or not source.match("sober-*.json"):
            raise ValueError("backup")
        raw = self.read(source)
        parse_config(raw)
        if instances():
            raise RuntimeError("Sober")
        self.backup()
        with tempfile.NamedTemporaryFile(dir=self.file.parent, delete=False) as out:
            temp = Path(out.name)
            try:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
                os.replace(temp, self.file)
            finally:
                temp.unlink(missing_ok=True)

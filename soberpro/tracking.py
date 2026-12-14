"""Extract game and Vulkan device IDs and connection transitions from current Sober logs."""

import re
from dataclasses import dataclass
from datetime import datetime

from .roblox import job_id, number

JOIN = re.compile(r"\[FLog::Output\] ! Joining game '([0-9a-fA-F-]+)' place ([0-9]+)\b")
STAMP = re.compile(r"Roblox: (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z")
VULKAN = re.compile(
    r"\[FLog::Graphics\] Vulkan Device: Vendor ([0-9a-fA-F]{4}) Device ([0-9a-fA-F]{4})\s*$"
)
LEAVE = (
    "[FLog::SingleSurfaceApp] leaveUGCGameInternal",
    "[FLog::Network] Time to disconnect replication data:",
    "[DFLog::NetworkClient] Client:Disconnect",
    "onGameLeaveBegin(",
)


@dataclass(frozen=True)
class Visit:
    place: int
    job: str
    universe: int | None = None


class LogReader:
    def __init__(self):
        self.vulkan_id = None
        self.identity = None
        self.offset = 0
        self.pending = self.active = None

    @staticmethod
    def current(line, since):
        if not since:
            return True
        stamp = STAMP.search(line)
        try:
            return bool(stamp and datetime.fromisoformat(stamp[1] + "+00:00").timestamp() >= since)
        except (ValueError, OverflowError, OSError):
            return False

    def consume(self, line, since=0):
        if any(event in line for event in LEAVE):
            self.pending = self.active = None
        elif match := VULKAN.search(line):
            if self.current(line, since):
                self.vulkan_id = f"{match[1]}:{match[2]}".lower()
        elif match := JOIN.search(line):
            self.pending = self.active = None
            try:
                if not self.current(line, since):
                    return
                self.pending = Visit(number(match[2]), job_id(match[1]))
            except (ValueError, OverflowError):
                return
        elif self.pending and "[FLog::GameJoinLoadTime]" in line:
            if uid := re.search(r"universeid:\s*([1-9][0-9]{0,17})\b", line):
                self.pending = Visit(self.pending.place, self.pending.job, int(uid[1]))
        elif self.pending and "[FLog::Network] Replicator created" in line:
            self.active, self.pending = self.pending, None

    def poll(self, directory, since):
        files = [p for p in directory.glob("*.log") if not p.is_symlink() and p.is_file()]
        latest = max(files, key=lambda p: p.stat().st_mtime_ns, default=None)
        if latest is None:
            self.__init__()
            return None
        info = latest.stat()
        identity = (latest, info.st_ino)
        if identity != self.identity or info.st_size < self.offset:
            self.__init__()
            self.identity = identity
            self.offset = max(0, info.st_size - 2**20)
        if self.offset < info.st_size:
            with latest.open("rb") as stream:
                stream.seek(self.offset)
                data = stream.read(2**20)
            # Do not consume a partial record while the client is writing.
            end = data.rfind(b"\n") + 1
            self.offset += end or (len(data) if len(data) == 2**20 else 0)
            for raw in data[:end].splitlines():
                self.consume(raw[:4096].decode("utf-8", "ignore"), since)
        return self.active

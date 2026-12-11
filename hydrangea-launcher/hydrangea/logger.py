from __future__ import annotations
import platform
import queue
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional

from hydrangea.constants import APP_VERSION


# ===========================================================================
# 1. LOGGER & PROCESS TRACKER
# ===========================================================================

@dataclass
class LogEntry:
    timestamp: str
    uptime_s: float
    source: str
    level: str
    message: str


@dataclass
class TrackedProcess:
    pid: int
    name: str
    kind: str
    state: str
    started_at: float
    ended_at: Optional[float] = None
    memory_mb: int = 0
    exit_code: Optional[int] = None
    detail: str = ""

    @property
    def elapsed_s(self) -> float:
        end = self.ended_at if self.ended_at is not None else time.monotonic()
        return max(0.0, end - self.started_at)


class HydrangeaLogger:
    def __init__(self, max_entries: int = 2500) -> None:
        self._lock = threading.Lock()
        self._start = time.monotonic()
        self._entries: List[LogEntry] = []
        self._max = max_entries
        self._processes: Dict[int, TrackedProcess] = {}
        self._next_vpid = 100
        self._ui_queue: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.log("kernel", "KERNEL", f"Hydrangea {APP_VERSION} core initialized ({platform.system()} {platform.machine()})")

    @property
    def uptime_s(self) -> float:
        return time.monotonic() - self._start

    def post_ui(self, fn: Callable[[], None]) -> None:
        self._ui_queue.put(fn)

    def drain_ui(self, limit: int = 80) -> None:
        for _ in range(limit):
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception as exc:
                self.log("ui", "ERROR", f"UI callback error: {exc}")

    def log(self, source: str, level: str, message: str) -> None:
        entry = LogEntry(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            uptime_s=self.uptime_s,
            source=source[:10],
            level=level.upper(),
            message=message.rstrip("\r\n"),
        )
        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self._max:
                self._entries = self._entries[-self._max :]

    def get_entries(self, level_filter: str = "ALL") -> List[LogEntry]:
        with self._lock:
            if not level_filter or level_filter == "ALL":
                return list(self._entries)
            return [e for e in self._entries if e.level == level_filter]

    def clear_entries(self) -> None:
        with self._lock:
            self._entries.clear()
        self.log("kernel", "KERNEL", "log buffer cleared")

    def register_process(self, name: str, kind: str, memory_mb: int = 0, real_pid: Optional[int] = None, detail: str = "") -> int:
        with self._lock:
            if real_pid is not None:
                pid = real_pid
            else:
                self._next_vpid += 1
                pid = self._next_vpid
            self._processes[pid] = TrackedProcess(
                pid=pid, name=name, kind=kind, state="running",
                started_at=time.monotonic(), memory_mb=memory_mb, detail=detail,
            )
            return pid

    def update_process(self, pid: int, state: Optional[str] = None, exit_code: Optional[int] = None, detail: Optional[str] = None) -> None:
        with self._lock:
            p = self._processes.get(pid)
            if not p:
                return
            if state:
                p.state = state
                if state in ("exited", "failed") and p.ended_at is None:
                    p.ended_at = time.monotonic()
            if exit_code is not None:
                p.exit_code = exit_code
            if detail is not None:
                p.detail = detail

    def get_processes(self) -> List[TrackedProcess]:
        with self._lock:
            return sorted(self._processes.values(), key=lambda x: x.started_at, reverse=True)

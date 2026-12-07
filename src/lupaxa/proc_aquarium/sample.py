"""One reading of a process."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessSample:
    """Point-in-time facts about one process."""

    pid: int
    ppid: int
    name: str
    command: str
    username: str
    cpu_percent: float
    memory_bytes: int
    status: str
    create_time: float
    uid: int

    def uptime(self, now: float) -> float:
        """Return seconds since the process was created, never negative."""
        return max(0.0, now - self.create_time)

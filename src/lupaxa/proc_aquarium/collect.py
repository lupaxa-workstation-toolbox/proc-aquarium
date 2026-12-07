"""Read process samples from the operating system."""

from __future__ import annotations

from typing import Protocol

import psutil

from lupaxa.proc_aquarium.sample import ProcessSample


class ProcessSource(Protocol):
    """Something that can take one process snapshot."""

    def snapshot(self) -> tuple[ProcessSample, ...]:
        """Return the processes visible at this moment."""
        raise NotImplementedError


class PsutilSource:
    """Process source backed by psutil. CPU samples do not block."""

    def snapshot(self) -> tuple[ProcessSample, ...]:
        """Return one non-blocking sample of current processes."""
        found: list[ProcessSample] = []
        for proc in psutil.process_iter(["pid", "ppid", "name", "username", "memory_info", "status", "create_time", "uids", "cmdline"]):
            try:
                info = proc.info
                cpu = proc.cpu_percent(interval=None)
            except (psutil.Error, OSError):
                continue
            found.append(_sample(info, cpu))
        return tuple(found)


def psutil_kill(pid: int) -> None:
    """Ask the operating system to kill a process."""
    psutil.Process(pid).kill()


def _as_int(value: object, default: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value


def _as_float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    return float(value)


def _sample(info: dict[str, object], cpu: float) -> ProcessSample:
    name = str(info.get("name") or "")
    cmdline = info.get("cmdline")
    command = " ".join(str(part) for part in cmdline) if isinstance(cmdline, list) and cmdline else name
    username = info.get("username")
    memory = info.get("memory_info")
    rss = _as_int(getattr(memory, "rss", 0))
    uids = info.get("uids")
    uid = _as_int(getattr(uids, "real", -1), default=-1)
    return ProcessSample(
        pid=_as_int(info.get("pid")),
        ppid=_as_int(info.get("ppid")),
        name=name,
        command=command,
        username=str(username or ""),
        cpu_percent=float(cpu),
        memory_bytes=rss,
        status=str(info.get("status") or ""),
        create_time=_as_float(info.get("create_time")),
        uid=uid,
    )

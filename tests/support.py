"""Shared sample builder for the aquarium tests."""

from __future__ import annotations

from lupaxa.proc_aquarium.sample import ProcessSample


def sample(
    pid: int,
    *,
    ppid: int = 1,
    name: str = "work",
    command: str = "",
    username: str = "ada",
    cpu: float = 1.0,
    memory: int = 10 * 1024 * 1024,
    status: str = "running",
    uid: int = 501,
    create_time: float = 1_000.0,
) -> ProcessSample:
    return ProcessSample(
        pid=pid,
        ppid=ppid,
        name=name,
        command=command or name,
        username=username,
        cpu_percent=cpu,
        memory_bytes=memory,
        status=status,
        create_time=create_time,
        uid=uid,
    )

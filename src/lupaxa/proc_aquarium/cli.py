"""Command-line entry point."""

from __future__ import annotations

from collections.abc import Callable

from lupaxa.proc_aquarium.collect import ProcessSource, PsutilSource, psutil_kill
from lupaxa.proc_aquarium.config import parse_settings
from lupaxa.proc_aquarium.dock import adopt

EXIT_OK = 0


def main(argv: list[str] | None = None, source: ProcessSource | None = None, killer: Callable[[int], None] | None = None) -> int:
    """Open the aquarium window. Return a process exit code."""
    settings = parse_settings(argv)
    active_source = source if source is not None else PsutilSource()
    active_killer = killer if killer is not None else psutil_kill
    adopt()
    from lupaxa.proc_aquarium.window import run  # noqa: E402

    run(settings, active_source, active_killer)
    return EXIT_OK

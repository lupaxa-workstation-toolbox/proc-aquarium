"""Command-line options and the optional config file."""

from __future__ import annotations

import argparse
import tomllib
from dataclasses import dataclass
from pathlib import Path

from lupaxa.proc_aquarium.version import get_version

THEMES = ("reef", "dusk", "mono")
SELECTS = ("both", "cpu", "memory")
DEFAULT_CONFIG = Path.home() / ".config" / "proc-aquarium" / "config.toml"
# Upper bound in MiB, in drawn-size order. A shark is everything above the last bound.
BAND_NAMES = ("seahorse", "goldfish", "starfish", "clownfish", "tang", "jellyfish", "puffer", "turtle", "octopus")
DEFAULT_BAND_MIB = (100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0, 850.0, 1024.0)


@dataclass(frozen=True)
class Settings:
    """Resolved aquarium settings."""

    cpu_threshold: float = 50.0
    memory_threshold_bytes: int = 512 * 1024 * 1024
    refresh_seconds: float = 1.0
    theme: str = "reef"
    max_fish: int = 80
    hide: tuple[str, ...] = ()
    band_mib: tuple[float, ...] = DEFAULT_BAND_MIB
    select: str = "both"


def _positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a positive number: {value}") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError(f"expected a positive number: {value}")
    return number


def _cpu_threshold(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"CPU threshold must be from 0 to 100: {value}") from exc
    if number < 0 or number > 100:
        raise argparse.ArgumentTypeError(f"CPU threshold must be from 0 to 100: {value}")
    return number


def _non_negative_int(value: str) -> int:
    if not value.isdigit():
        raise argparse.ArgumentTypeError(f"expected a non-negative integer: {value}")
    return int(value)


def build_parser() -> argparse.ArgumentParser:
    """Return the proc-aquarium argument parser."""
    parser = argparse.ArgumentParser(prog="proc-aquarium", description="Watch processes swim as pictured animals in a window.")
    parser.add_argument("--config", type=Path, default=None, help="TOML config file. Defaults to ~/.config/proc-aquarium/config.toml when that file exists.")
    parser.add_argument("--cpu-threshold", type=_cpu_threshold, default=None, help="CPU percent that makes a fish glow (default: 50).")
    parser.add_argument("--memory-threshold", type=_positive_float, default=None, help="Memory, in MiB, that makes a fish glow (default: 512).")
    parser.add_argument("--refresh", type=_positive_float, default=None, help="Seconds between samples (default: 1).")
    parser.add_argument("--theme", choices=THEMES, default=None, help="Colour theme: reef, dusk, or mono.")
    parser.add_argument("--max-fish", type=_non_negative_int, default=None, help="How many processes to draw. The rest are only counted (default: 80).")
    parser.add_argument("--select", choices=SELECTS, default=None, help="Which processes fill empty seats: both, cpu, or memory (default: both).")
    parser.add_argument("--hide", action="append", default=None, help="Glob of process names to leave out of the tank. Repeat for more than one.")
    for name, default in zip(BAND_NAMES, DEFAULT_BAND_MIB, strict=True):
        parser.add_argument(f"--{name}-mb", dest=name, type=_positive_float, default=None, help=f"Upper memory for a {name}, in MiB (default: {default:g}). Anything above the last bound is a shark.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {get_version()}")
    return parser


def _read_toml(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as handle:
            loaded = tomllib.load(handle)
    except OSError as exc:
        raise SystemExit(f"proc-aquarium: error: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise SystemExit(f"proc-aquarium: error: {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise SystemExit(f"proc-aquarium: error: {path}: expected a table")
    return loaded


def _as_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"proc-aquarium: error: {label} must be a number")
    return float(value)


def _as_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"proc-aquarium: error: {label} must be an integer")
    return value


def _as_strings(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return tuple(value)
    raise SystemExit("proc-aquarium: error: hide must be a string or a list of strings")


@dataclass(frozen=True)
class _FileSettings:
    cpu_threshold: float | None = None
    memory_threshold_bytes: int | None = None
    refresh_seconds: float | None = None
    theme: str | None = None
    max_fish: int | None = None
    hide: tuple[str, ...] | None = None
    bands: dict[str, float] | None = None
    select: str | None = None


def _from_file(path: Path) -> _FileSettings:
    data = _read_toml(path)
    cpu_threshold = None
    memory_threshold_bytes = None
    refresh_seconds = None
    theme = None
    max_fish = None
    hide = None
    bands: dict[str, float] = {}
    select = None
    if "cpu_threshold" in data:
        number = _as_float(data["cpu_threshold"], "cpu_threshold")
        if number < 0 or number > 100:
            raise SystemExit("proc-aquarium: error: cpu_threshold must be from 0 to 100")
        cpu_threshold = number
    if "memory_threshold_mb" in data:
        number = _as_float(data["memory_threshold_mb"], "memory_threshold_mb")
        if number <= 0:
            raise SystemExit("proc-aquarium: error: memory_threshold_mb must be positive")
        memory_threshold_bytes = int(number * 1024 * 1024)
    if "refresh_seconds" in data:
        number = _as_float(data["refresh_seconds"], "refresh_seconds")
        if number <= 0:
            raise SystemExit("proc-aquarium: error: refresh_seconds must be positive")
        refresh_seconds = number
    if "theme" in data:
        theme_value = data["theme"]
        if theme_value not in THEMES:
            raise SystemExit(f"proc-aquarium: error: theme must be one of {', '.join(THEMES)}")
        theme = str(theme_value)
    if "max_fish" in data:
        number = _as_int(data["max_fish"], "max_fish")
        if number < 0:
            raise SystemExit("proc-aquarium: error: max_fish must be a non-negative integer")
        max_fish = number
    if "hide" in data:
        hide = _as_strings(data["hide"])
    for name in BAND_NAMES:
        label = f"{name}_mb"
        if label in data:
            number = _as_float(data[label], label)
            if number <= 0:
                raise SystemExit(f"proc-aquarium: error: {label} must be positive")
            bands[name] = number
    if "select" in data:
        select_value = data["select"]
        if select_value not in SELECTS:
            raise SystemExit(f"proc-aquarium: error: select must be one of {', '.join(SELECTS)}")
        select = str(select_value)
    return _FileSettings(cpu_threshold, memory_threshold_bytes, refresh_seconds, theme, max_fish, hide, bands, select)


def parse_settings(argv: list[str] | None = None) -> Settings:
    """Parse arguments and the optional TOML file into settings."""
    args = build_parser().parse_args(argv)
    file_values = _FileSettings()
    config_path = args.config
    if config_path is None and DEFAULT_CONFIG.is_file():
        config_path = DEFAULT_CONFIG
    if config_path is not None:
        file_values = _from_file(config_path)

    cpu = args.cpu_threshold if args.cpu_threshold is not None else file_values.cpu_threshold
    memory = int(args.memory_threshold * 1024 * 1024) if args.memory_threshold is not None else file_values.memory_threshold_bytes
    refresh = args.refresh if args.refresh is not None else file_values.refresh_seconds
    theme = args.theme if args.theme is not None else file_values.theme
    max_fish = args.max_fish if args.max_fish is not None else file_values.max_fish
    hide = tuple(args.hide) if args.hide is not None else file_values.hide
    select = args.select if args.select is not None else file_values.select
    return Settings(
        cpu_threshold=50.0 if cpu is None else cpu,
        memory_threshold_bytes=512 * 1024 * 1024 if memory is None else memory,
        refresh_seconds=1.0 if refresh is None else refresh,
        theme="reef" if theme is None else theme,
        max_fish=80 if max_fish is None else max_fish,
        hide=() if hide is None else hide,
        band_mib=_resolve_bands(args, file_values.bands or {}),
        select="both" if select is None else select,
    )


def _resolve_bands(args: argparse.Namespace, file_bands: dict[str, float]) -> tuple[float, ...]:
    """Merge flag and file band limits. Each bound must sit above the one before it."""
    values: list[float] = []
    previous = 0.0
    for name, default in zip(BAND_NAMES, DEFAULT_BAND_MIB, strict=True):
        chosen = getattr(args, name)
        if chosen is None:
            chosen = file_bands.get(name, default)
        if chosen <= previous:
            raise SystemExit(f"proc-aquarium: error: {name}_mb must be greater than the previous band")
        values.append(float(chosen))
        previous = float(chosen)
    return tuple(values)

"""Turn process samples into aquarium animals."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, replace

from lupaxa.proc_aquarium.config import BAND_NAMES, DEFAULT_BAND_MIB, Settings
from lupaxa.proc_aquarium.sample import ProcessSample

SLEEPING = frozenset({"sleeping", "idle", "disk-sleep", "stopped", "parked", "locked"})
ZOMBIE = frozenset({"zombie", "dead"})


@dataclass(frozen=True)
class Creature:
    """One pictured animal, how long it is drawn, and how eagerly it crosses the tank."""

    name: str
    tempo: float
    body: float


# Small, slow animals first. Large, quick ones last.
# body is the longer side of the picture, as a fraction of the tank height.
# The seahorse picture is the tall one, so this fraction is its height. It stays under a goldfish.
CREATURES = (
    Creature("seahorse", 0.45, 0.032),
    Creature("starfish", 0.28, 0.09),
    Creature("jellyfish", 0.4, 0.13),
    Creature("clownfish", 0.85, 0.10),
    Creature("tang", 1.25, 0.12),
    Creature("goldfish", 0.8, 0.08),
    Creature("puffer", 0.7, 0.15),
    Creature("turtle", 0.5, 0.20),
    Creature("octopus", 0.9, 0.28),
    Creature("shark", 1.35, 0.34),
)

BY_NAME = {creature.name: creature for creature in CREATURES}
MIB = 1024 * 1024

# Upper bound in MiB, in drawn-size order. The last animal is everything above the previous bound.
MEMORY_BANDS: tuple[tuple[str, float | None], ...] = tuple(zip(BAND_NAMES, DEFAULT_BAND_MIB, strict=True)) + (("shark", None),)


@dataclass(frozen=True)
class Fish:
    """A process drawn as one animal."""

    sample: ProcessSample
    units: int
    speed: float
    role: str
    glowing: bool
    posture: str
    creature: str
    scale: float
    tempo: float
    school: int | None = None


@dataclass(frozen=True)
class Plankton:
    """Processes that did not fit in the tank."""

    count: int


def units_for(memory_bytes: int, bands: tuple[float, ...]) -> int:
    """Return the 1-based memory band for this resident size."""
    for index, limit in enumerate(bands, start=1):
        if memory_bytes <= limit * MIB:
            return index
    return len(bands) + 1


def speed_for(cpu_percent: float) -> float:
    """Map CPU use to a speed from 0 to 1."""
    if cpu_percent <= 0:
        return 0.0
    return min(1.0, cpu_percent / 100.0)


def posture_for(status: str) -> str:
    """Map a process status to swim, sleep, or zombie."""
    if status in ZOMBIE:
        return "zombie"
    if status in SLEEPING:
        return "sleep"
    return "swim"


def creature_for_memory(memory_bytes: int, bands: tuple[float, ...]) -> Creature:
    """Pick the animal for this resident size. The band is absolute, not a rank in the tank."""
    return BY_NAME[MEMORY_BANDS[units_for(memory_bytes, bands) - 1][0]]


def classify(sample: ProcessSample, settings: Settings, *, latched_posture: str | None = None) -> Fish:
    """Build an animal from one sample and the alert thresholds."""
    units = units_for(sample.memory_bytes, settings.band_mib)
    posture = posture_for(sample.status)
    if latched_posture is not None and latched_posture != "zombie" and posture != "zombie":
        posture = latched_posture
    animal = creature_for_memory(sample.memory_bytes, settings.band_mib)
    glowing = sample.cpu_percent >= settings.cpu_threshold or sample.memory_bytes >= settings.memory_threshold_bytes
    return Fish(
        sample=sample,
        units=units,
        speed=speed_for(sample.cpu_percent),
        role="system" if sample.uid == 0 else "user",
        glowing=glowing,
        posture=posture,
        creature=animal.name,
        scale=animal.body,
        tempo=animal.tempo,
    )


def _hidden(sample: ProcessSample, patterns: tuple[str, ...]) -> bool:
    command_name = sample.command.split()[0] if sample.command.split() else sample.name
    return any(fnmatch.fnmatch(sample.name, pattern) or fnmatch.fnmatch(command_name, pattern) for pattern in patterns)


def select_visible(
    samples: tuple[ProcessSample, ...],
    settings: Settings,
    *,
    keep: frozenset[int] = frozenset(),
    latched_posture: dict[int, str] | None = None,
) -> tuple[tuple[Fish, ...], Plankton | None]:
    """Hide configured names, keep the animals already on screen, and count the rest."""
    visible = [sample for sample in samples if not _hidden(sample, settings.hide)]
    if not visible or settings.max_fish <= 0:
        return (), Plankton(len(visible)) if visible else None
    chosen = _choose(visible, settings, keep)
    overflow = [sample for sample in visible if sample.pid not in {item.pid for item in chosen}]
    fish = _with_schools(tuple(_classify_latched(sample, settings, latched_posture) for sample in chosen))
    plankton = Plankton(len(overflow)) if overflow else None
    return fish, plankton


def _classify_latched(sample: ProcessSample, settings: Settings, latched_posture: dict[int, str] | None) -> Fish:
    posture = None if latched_posture is None else latched_posture.get(sample.pid)
    return classify(sample, settings, latched_posture=posture)


def _choose(visible: list[ProcessSample], settings: Settings, keep: frozenset[int]) -> list[ProcessSample]:
    """Keep residents, then fill empty seats from the selected ranking."""
    by_pid = {sample.pid: sample for sample in visible}
    chosen = [by_pid[pid] for pid in keep if pid in by_pid]
    chosen_ids = {sample.pid for sample in chosen}
    pool = [sample for sample in visible if sample.pid not in chosen_ids]
    while len(chosen) < settings.max_fish and pool:
        _sort_pool(pool, settings.select, len(chosen))
        pick = pool.pop(0)
        chosen.append(pick)
        chosen_ids.add(pick.pid)
    return chosen


def _sort_pool(pool: list[ProcessSample], mode: str, seats: int) -> None:
    """Order the remaining processes for the next empty seat."""
    if mode == "cpu" or (mode == "both" and seats % 2 == 0):
        pool.sort(key=lambda item: (item.cpu_percent, item.memory_bytes, item.pid), reverse=True)
    else:
        pool.sort(key=lambda item: (item.memory_bytes, item.cpu_percent, item.pid), reverse=True)


def _with_schools(fish: tuple[Fish, ...]) -> tuple[Fish, ...]:
    pids = {item.sample.pid for item in fish}
    schooled: list[Fish] = []
    for item in fish:
        parent = item.sample.ppid
        school = parent if parent in pids and parent != item.sample.pid else None
        schooled.append(replace(item, school=school))
    return tuple(schooled)


def display_order(fish: tuple[Fish, ...], sort_key: str) -> tuple[Fish, ...]:
    """Order animals for keyboard selection."""
    if sort_key == "memory":
        return tuple(sorted(fish, key=lambda item: (-item.sample.memory_bytes, item.sample.pid)))
    if sort_key == "pid":
        return tuple(sorted(fish, key=lambda item: item.sample.pid))
    if sort_key == "name":
        return tuple(sorted(fish, key=lambda item: (item.sample.name.casefold(), item.sample.pid)))
    return tuple(sorted(fish, key=lambda item: (-item.sample.cpu_percent, item.sample.pid)))


def matches_query(fish: Fish, query: str) -> bool:
    """Return whether an animal matches a name, command, or user filter."""
    if not query:
        return True
    needle = query.casefold()
    haystack = (fish.sample.name, fish.sample.command, fish.sample.username)
    return any(needle in field.casefold() for field in haystack)

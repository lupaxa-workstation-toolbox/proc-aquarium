"""Move animals across the tank in pixels."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from lupaxa.proc_aquarium.fish import Fish


@dataclass(frozen=True)
class Spot:
    """Where one animal is, as a fraction of the tank."""

    x: float
    depth: float


def depth_for(pid: int, posture: str) -> float:
    """Scatter a new animal through the full height. Zombies stay near the top."""
    if posture == "zombie":
        return 0.04
    mixed = (pid * 1103515245 + 12345) & 0x7FFFFFFF
    return 0.06 + (mixed % 1000) / 1000 * 0.88


def _seats(fish: tuple[Fish, ...] | list[Fish], width: int, span_of: Callable[[Fish], int], rng: random.Random) -> dict[int, tuple[float, float]]:
    """Drop each animal somewhere it fits, before it starts swimming."""
    seats: dict[int, tuple[float, float]] = {}
    for item in fish:
        room = max(1.0, float(width - max(0, span_of(item))))
        depth = 0.04 if item.posture == "zombie" else rng.uniform(0.05, 0.95)
        seats[item.sample.pid] = (rng.uniform(0.0, room), depth)
    return seats


def arrange(spots: dict[int, Spot], fish: tuple[Fish, ...], width: int, dt: float, span_of: Callable[[Fish], int], rng: random.Random | None = None, *, inside: bool = False) -> dict[int, Spot]:
    """Advance the animals that are still running and drop the ones that have gone."""
    established = bool(spots)
    generator = rng if rng is not None else random.Random()  # noqa: S311
    ordered = tuple(sorted(fish, key=lambda item: item.school is not None))
    pending = [item for item in ordered if item.sample.pid not in spots] if inside or not established else []
    seats = _seats(pending, width, span_of, generator) if pending else {}
    nxt: dict[int, Spot] = {}
    for item in ordered:
        pid = item.sample.pid
        known = spots.get(item.school) if item.school is not None else None
        if known is None and item.school is not None:
            known = nxt.get(item.school)
        if pid in spots:
            depth = 0.04 if item.posture == "zombie" else spots[pid].depth
            travelled = item.tempo * (22.0 + item.speed * 320.0) * dt
            x = spots[pid].x - travelled
            if x < -span_of(item):
                x = float(width)
        elif pid in seats:
            x, depth = seats[pid]
        else:
            depth = depth_for(pid, item.posture)
            if known is not None and item.posture != "zombie":
                depth = min(0.94, max(0.06, depth * 0.65 + known.depth * 0.35))
            x = float(width + 16)
        nxt[pid] = Spot(x=x, depth=depth)
    return nxt


def scale_spots(spots: dict[int, Spot], old_width: int, new_width: int) -> dict[int, Spot]:
    """Keep each animal at the same fraction of the tank when the window width changes."""
    if old_width <= 0 or old_width == new_width:
        return spots
    factor = new_width / old_width
    return {pid: Spot(x=spot.x * factor, depth=spot.depth) for pid, spot in spots.items()}


def lane_y(depth: float, water_height: int, sprite_height: int) -> int:
    """Turn a depth from 0 to 1 into a pixel row."""
    span = max(0, water_height - sprite_height)
    return int(round(min(1.0, max(0.0, depth)) * span))


def animal_at(rects: tuple[tuple[int, int, int, int, int], ...], x: int, y: int) -> int | None:
    """Return the topmost animal whose box contains the point."""
    found: int | None = None
    for pid, left, top, width, height in rects:
        if left <= x < left + width and top <= y < top + height:
            found = pid
    return found

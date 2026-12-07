"""Animals cross the tank from right to left and fill its height."""

from __future__ import annotations

import random
from dataclasses import replace

from lupaxa.proc_aquarium.config import Settings
from lupaxa.proc_aquarium.fish import classify
from lupaxa.proc_aquarium.motion import Spot, animal_at, arrange, depth_for, lane_y, scale_spots
from tests.support import sample


def test_the_first_frame_is_scattered_and_later_arrivals_enter_from_the_right() -> None:
    settings = Settings()
    resident = classify(sample(3), settings)
    spots = arrange({}, (resident,), 800, 0.0, lambda _fish: 100, rng=random.Random(1))  # noqa: S311
    assert 0 <= spots[3].x <= 700
    arrival = classify(sample(9), settings)
    nxt = arrange(spots, (resident, arrival), 800, 0.0, lambda _fish: 100)
    assert nxt[9].x > 800


def test_animals_swim_left_and_wrap_past_the_left_edge() -> None:
    fish = classify(sample(3, cpu=100), Settings())
    nxt = arrange({3: Spot(x=10, depth=0.5)}, (fish,), 800, 1.0, lambda _fish: 40)
    assert nxt[3].x == 800


def test_zombies_stay_near_the_top_and_children_sit_near_a_parent() -> None:
    settings = Settings()
    parent = classify(sample(10), settings)
    child = replace(classify(sample(11, ppid=10), settings), school=10)
    zombie = classify(sample(4, status="zombie"), settings)
    spots = {10: Spot(x=100, depth=0.2), 4: Spot(x=200, depth=0.8)}
    nxt = arrange(spots, (parent, child, zombie), 800, 0.0, lambda _fish: 40)
    expected = depth_for(11, "swim") * 0.65 + 0.2 * 0.35
    assert nxt[11].depth == expected
    assert nxt[4].depth == 0.04


def test_the_opening_frame_is_scattered_and_later_frames_keep_swimming() -> None:
    fish = tuple(classify(sample(pid, cpu=50), Settings()) for pid in (4, 9, 2, 7))
    spots = arrange({}, fish, 800, 0.0, lambda _fish: 80, rng=random.Random(1))  # noqa: S311
    assert len({(round(spot.x, 3), round(spot.depth, 3)) for spot in spots.values()}) == 4
    for spot in spots.values():
        assert 0 <= spot.x <= 720
        assert 0.05 <= spot.depth <= 0.95
    nxt = arrange(spots, fish, 800, 1.0, lambda _fish: 80, rng=random.Random(2))  # noqa: S311
    for pid, spot in spots.items():
        assert nxt[pid].depth == spot.depth
        assert nxt[pid].x < spot.x


def test_positions_scale_when_the_tank_grows() -> None:
    spots = {3: Spot(x=400, depth=0.4), 9: Spot(x=800, depth=0.2)}
    scaled = scale_spots(spots, 800, 1600)
    assert scaled[3].x == 800
    assert scaled[9].x == 1600
    assert scaled[3].depth == 0.4
    assert scale_spots(spots, 800, 800) is spots


def test_depth_uses_the_full_water_and_the_top_animal_wins_a_click() -> None:
    assert lane_y(0, 200, 50) == 0
    assert lane_y(1, 200, 50) == 150
    rects = ((1, 0, 0, 10, 10), (2, 0, 0, 10, 10))
    assert animal_at(rects, 1, 1) == 2
    assert animal_at(rects, 20, 20) is None

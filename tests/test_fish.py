"""Fish size, speed, colour role, posture, and plankton grouping."""

from __future__ import annotations

from lupaxa.proc_aquarium.config import Settings
from lupaxa.proc_aquarium.fish import classify, display_order, matches_query, select_visible
from tests.support import sample


def test_the_tank_has_ten_different_animals() -> None:
    from lupaxa.proc_aquarium.fish import CREATURES

    names = [item.name for item in CREATURES]
    assert len(names) == len(set(names)) == 10
    assert {"seahorse", "starfish", "octopus"} <= set(names)
    assert len({item.tempo for item in CREATURES}) == 10


def test_size_follows_memory_and_speed_follows_cpu() -> None:
    settings = Settings()
    tiny = classify(sample(3, memory=1024), settings)
    middle = classify(sample(3, memory=150 * 1024 * 1024), settings)
    large = classify(sample(3, memory=5 * 1024 * 1024 * 1024, cpu=80), settings)
    assert (tiny.creature, middle.creature, large.creature) == ("seahorse", "goldfish", "shark")
    assert tiny.scale < middle.scale < large.scale
    assert tiny.tempo < middle.tempo < large.tempo
    assert tiny.speed == 0.01
    assert large.speed == 0.8


def test_system_and_user_roles_and_the_glow_threshold() -> None:
    settings = Settings(cpu_threshold=50, memory_threshold_bytes=512 * 1024 * 1024)
    user = classify(sample(1, uid=501, cpu=10), settings)
    root = classify(sample(2, uid=0, cpu=10), settings)
    hot = classify(sample(3, cpu=90), settings)
    big = classify(sample(4, cpu=1, memory=600 * 1024 * 1024), settings)
    assert user.role == "user"
    assert user.glowing is False
    assert root.role == "system"
    assert hot.glowing is True
    assert big.glowing is True


def test_zombies_and_sleepers_use_their_own_pictures() -> None:
    settings = Settings()
    memory = 40 * 1024 * 1024
    swimmer = classify(sample(3, memory=memory), settings)
    zombie = classify(sample(3, status="zombie", memory=memory), settings)
    sleeper = classify(sample(3, status="sleeping", memory=memory), settings)
    assert zombie.posture == "zombie"
    assert sleeper.posture == "sleep"
    assert swimmer.creature == zombie.creature == sleeper.creature


def test_animals_follow_memory_bands_and_small_ones_share_a_picture() -> None:
    settings = Settings(max_fish=40)
    mib = 1024 * 1024
    small = tuple(sample(pid, memory=mib) for pid in range(30))
    samples = small + (sample(100, memory=150 * mib), sample(101, memory=450 * mib), sample(102, memory=2 * 1024 * mib))
    fish, _plankton = select_visible(samples, settings)
    by_pid = {item.sample.pid: item.creature for item in fish}
    assert {by_pid[pid] for pid in range(30)} == {"seahorse"}
    assert (by_pid[100], by_pid[101], by_pid[102]) == ("goldfish", "tang", "shark")
    assert classify(sample(1, memory=100 * mib), settings).creature == "seahorse"
    assert classify(sample(1, memory=100 * mib + 1), settings).creature == "goldfish"


def test_custom_bands_move_the_animals() -> None:
    settings = Settings(band_mib=(1, 2, 3, 4, 5, 6, 7, 8, 9))
    mib = 1024 * 1024
    assert classify(sample(1, memory=mib), settings).creature == "seahorse"
    assert classify(sample(1, memory=2 * mib), settings).creature == "goldfish"
    assert classify(sample(1, memory=10 * mib), settings).creature == "shark"


def test_select_can_keep_the_hottest_the_largest_or_both() -> None:
    mib = 1024 * 1024
    samples = (
        sample(1, cpu=90, memory=5 * mib),
        sample(2, cpu=10, memory=800 * mib),
        sample(3, cpu=40, memory=50 * mib),
        sample(4, cpu=1, memory=1 * mib),
    )
    hottest, _plankton = select_visible(samples, Settings(max_fish=2, select="cpu"))
    largest, _plankton = select_visible(samples, Settings(max_fish=2, select="memory"))
    both, _plankton = select_visible(samples, Settings(max_fish=3))
    assert [item.sample.pid for item in hottest] == [1, 3]
    assert [item.sample.pid for item in largest] == [2, 3]
    assert [item.sample.pid for item in both] == [1, 2, 3]


def test_children_school_with_a_visible_parent() -> None:
    settings = Settings()
    fish, _plankton = select_visible((sample(10), sample(11, ppid=10)), settings)
    by_pid = {item.sample.pid: item for item in fish}
    assert by_pid[11].school == 10
    assert by_pid[10].school is None


def test_the_cast_stays_when_cpu_order_flips() -> None:
    settings = Settings(max_fish=1)
    first, _plankton = select_visible((sample(1, cpu=10), sample(2, cpu=40)), settings)
    assert [item.sample.pid for item in first] == [2]
    second, _plankton = select_visible((sample(1, cpu=45), sample(2, cpu=1)), settings, keep=frozenset({2}))
    assert [item.sample.pid for item in second] == [2]


def test_overflow_becomes_plankton_and_hidden_names_stay_out() -> None:
    settings = Settings(max_fish=1, hide=("kernel*",))
    samples = (
        sample(1, name="kernel_task", cpu=99),
        sample(2, name="hot", cpu=40),
        sample(3, name="warm", cpu=20),
    )
    fish, plankton = select_visible(samples, settings)
    assert [item.sample.pid for item in fish] == [2]
    assert plankton is not None
    assert plankton.count == 1


def test_filter_matches_name_or_user_and_sort_orders_the_table() -> None:
    settings = Settings()
    fish, _plankton = select_visible((sample(1, name="vim", username="ada", cpu=5), sample(2, name="gcc", username="root", cpu=20)), settings)
    assert [item.sample.pid for item in fish if matches_query(item, "ada")] == [1]
    assert [item.sample.name for item in display_order(fish, "name")] == ["gcc", "vim"]
    assert [item.sample.pid for item in display_order(fish, "cpu")] == [2, 1]

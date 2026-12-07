"""Argument parsing and the TOML config file."""

from __future__ import annotations

from pathlib import Path

import pytest

from lupaxa.proc_aquarium.config import parse_settings


def test_flags_override_the_config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "config.toml"
    config.write_text('cpu_threshold = 10\nmax_fish = 3\nhide = ["kernel*"]\ntheme = "dusk"\n', encoding="utf-8")
    monkeypatch.setattr("lupaxa.proc_aquarium.config.DEFAULT_CONFIG", tmp_path / "missing.toml")
    settings = parse_settings(["--config", str(config), "--cpu-threshold", "80", "--max-fish", "7"])
    assert settings.cpu_threshold == 80
    assert settings.max_fish == 7
    assert settings.hide == ("kernel*",)
    assert settings.theme == "dusk"


def test_band_flags_override_the_config_file_and_keep_the_other_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "config.toml"
    config.write_text("seahorse_mb = 10\ngoldfish_mb = 40\n", encoding="utf-8")
    monkeypatch.setattr("lupaxa.proc_aquarium.config.DEFAULT_CONFIG", tmp_path / "missing.toml")
    settings = parse_settings(["--config", str(config), "--goldfish-mb", "80"])
    assert settings.band_mib[0] == 10
    assert settings.band_mib[1] == 80
    assert settings.band_mib[2:] == (300, 400, 500, 600, 700, 850, 1024)


def test_a_band_must_sit_above_the_one_before_it() -> None:
    with pytest.raises(SystemExit, match="goldfish_mb must be greater than the previous band"):
        parse_settings(["--seahorse-mb", "200", "--goldfish-mb", "50"])


def test_the_example_config_file_parses() -> None:
    example = Path("examples/config.toml")
    settings = parse_settings(["--config", str(example)])
    assert settings.cpu_threshold == 50
    assert settings.memory_threshold_bytes == 512 * 1024 * 1024
    assert settings.refresh_seconds == 1
    assert settings.theme == "reef"
    assert settings.max_fish == 80
    assert settings.hide == ("kernel_task",)
    assert settings.band_mib == (100, 200, 300, 400, 500, 600, 700, 850, 1024)
    assert settings.select == "both"
    assert example.read_text(encoding="utf-8").strip() in Path("README.md").read_text(encoding="utf-8")


def test_select_flag_overrides_the_config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "config.toml"
    config.write_text('select = "cpu"\n', encoding="utf-8")
    monkeypatch.setattr("lupaxa.proc_aquarium.config.DEFAULT_CONFIG", tmp_path / "missing.toml")
    settings = parse_settings(["--config", str(config), "--select", "memory"])
    assert settings.select == "memory"


def test_invalid_threshold_exits_with_code_2() -> None:
    with pytest.raises(SystemExit) as exc:
        parse_settings(["--cpu-threshold", "200"])
    assert exc.value.code == 2

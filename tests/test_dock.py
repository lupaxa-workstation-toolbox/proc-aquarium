"""The Dock name stays with the app bundle instead of relaunching forever."""

from __future__ import annotations

import lupaxa.proc_aquarium.dock as dock


def test_a_bundled_process_is_not_relaunched(monkeypatch) -> None:
    monkeypatch.setattr(dock.sys, "platform", "darwin")
    monkeypatch.setenv("PROC_AQUARIUM_BUNDLED", "1")
    monkeypatch.setattr(dock.os, "execv", lambda *_args: (_ for _ in ()).throw(AssertionError("relaunched")))
    dock.adopt()

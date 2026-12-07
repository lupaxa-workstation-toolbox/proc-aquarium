"""Pause and the confirmation before a process is ended."""

from __future__ import annotations

from lupaxa.proc_aquarium.session import Session


def test_pause_and_confirmed_kill() -> None:
    session = Session()
    session.toggle_pause()
    assert session.paused is True
    assert session.status == "Paused"
    assert session.ask_kill() is False
    session.select(15)
    assert session.ask_kill() is True
    session.cancel_kill()
    assert session.confirming is False
    session.ask_kill()
    killed: list[int] = []
    session.confirm_kill(killed.append)
    assert killed == [15]
    assert session.selected_pid is None
    assert session.confirming is False

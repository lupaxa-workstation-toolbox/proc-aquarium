"""Pause, selection, and the confirmed end of a process."""

from __future__ import annotations

from collections.abc import Callable


class Session:
    """The choices the window remembers between frames."""

    def __init__(self) -> None:
        """Start with nothing selected and sampling running."""
        self.paused = False
        self.selected_pid: int | None = None
        self.confirming = False
        self.status = ""

    def toggle_pause(self) -> None:
        """Stop or resume sampling."""
        self.paused = not self.paused
        self.status = "Paused" if self.paused else ""

    def select(self, pid: int | None) -> None:
        """Choose an animal and close any pending confirmation."""
        self.selected_pid = pid
        self.confirming = False

    def ask_kill(self) -> bool:
        """Open the confirmation when an animal is selected."""
        if self.selected_pid is None:
            self.status = "Select an animal first"
            return False
        self.confirming = True
        self.status = ""
        return True

    def cancel_kill(self) -> None:
        """Leave the process running."""
        self.confirming = False

    def confirm_kill(self, killer: Callable[[int], None]) -> None:
        """End the selected process after the confirmation."""
        if not self.confirming or self.selected_pid is None:
            return
        pid = self.selected_pid
        killer(pid)
        self.status = f"Ended {pid}"
        self.confirming = False
        self.selected_pid = None

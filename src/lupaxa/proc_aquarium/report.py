"""Plain text for the process card."""

from __future__ import annotations


def format_memory(num_bytes: int) -> str:
    """Format a byte count in MiB or GiB."""
    mib = num_bytes / (1024 * 1024)
    if mib >= 1024:
        return f"{mib / 1024:.1f} GiB"
    if mib >= 10:
        return f"{mib:.0f} MiB"
    return f"{mib:.1f} MiB"


def format_uptime(seconds: float) -> str:
    """Format a duration as seconds, minutes, or hours."""
    whole = max(0, int(seconds))
    hours, rem = divmod(whole, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def process_count(shown: int, total: int) -> str:
    """Describe how many processes are drawn."""
    if shown < total:
        return f"{shown} of {total} processes"
    if total == 1:
        return "1 process"
    return f"{total} processes"

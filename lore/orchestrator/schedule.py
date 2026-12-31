"""The nightly processing window (default 00:05-08:00 Europe/Istanbul).

One pure place for the boundary arithmetic: whether a moment is inside the
window (`in_window`), when the window next opens (`next_window_start`), and
when the current window closes (`window_deadline`). The environment and
`[lore.processing_window]` configure it (lore.config.ProcessingWindowConfig).

Times are always passed in UTC (aware datetimes); the window's own timezone
decides the wall clock. A window may cross midnight (`22:00-06:00`): then
`in_window` is true before the end or at/after the start. The end is
exclusive and the start inclusive, so 00:04 is out, 00:05 is in, 07:59 is in
and 08:00 is out. A disabled window is always open, and `enabled(config)` is
the one seam a test can patch.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from lore.config import ProcessingWindowConfig

UTC = timezone.utc


def enabled(config) -> bool:
    """Whether the configured processing window applies (False: always open)."""
    return bool(getattr(config.processing_window, "enabled", False))


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        return moment.replace(tzinfo=UTC)
    return moment


def _clock(text: str) -> time:
    hour, minute = text.split(":", 1)
    return time(int(hour), int(minute))


def _zone(window: ProcessingWindowConfig) -> ZoneInfo:
    return ZoneInfo(window.timezone)


def _local(moment: datetime, window: ProcessingWindowConfig) -> datetime:
    return _aware(moment).astimezone(_zone(window))


def in_window(moment: datetime, window: ProcessingWindowConfig) -> bool:
    """Whether `moment` falls inside `window` (start inclusive, end exclusive)."""
    if not window.enabled:
        return True
    start, end = _clock(window.start), _clock(window.end)
    if start == end:
        return True  # a full-day window
    now = _local(moment, window).time()
    if start < end:
        return start <= now < end
    return now >= start or now < end  # crosses midnight


def open_for(config, moment: datetime) -> bool:
    """Whether processing may run at `moment` under `config`."""
    if not enabled(config):
        return True
    return in_window(moment, config.processing_window)


def next_window_start(config, moment: datetime) -> datetime:
    """When the window next opens (UTC). `moment` itself when already open
    or when the window is disabled."""
    if not enabled(config):
        return _aware(moment)
    window = config.processing_window
    local = _local(moment, window)
    if in_window(moment, window):
        return local.astimezone(UTC)
    start = _clock(window.start)
    candidate = datetime.combine(local.date(), start, tzinfo=local.tzinfo)
    if candidate <= local:
        candidate = datetime.combine(local.date() + timedelta(days=1), start,
                                    tzinfo=local.tzinfo)
    return candidate.astimezone(UTC)


def window_deadline(config, moment: datetime) -> datetime | None:
    """When the currently open window closes (UTC), or None when outside or
    disabled."""
    if not enabled(config) or not open_for(config, moment):
        return None
    window = config.processing_window
    local = _local(moment, window)
    start, end = _clock(window.start), _clock(window.end)
    if start == end:
        return None
    candidate = datetime.combine(local.date(), end, tzinfo=local.tzinfo)
    if start > end and local.time() >= start:
        candidate = datetime.combine(local.date() + timedelta(days=1), end,
                                     tzinfo=local.tzinfo)
    return candidate.astimezone(UTC)


def should_wait(config, moment: datetime, *, urgent: bool = False) -> bool:
    """Whether a not-yet-started job should wait for the next window."""
    return not urgent and not open_for(config, moment)


def window_end_label(config) -> str:
    """A short human label for the window, e.g. '00:05-08:00 Europe/Istanbul'."""
    window = config.processing_window
    return f"{window.start}-{window.end} {window.timezone}"


def next_start_label(config, moment: datetime) -> str:
    """Local wall-clock 'HH:MM' of the next window opening."""
    return next_window_start(config, moment).astimezone(
        _zone(config.processing_window)).strftime("%H:%M")

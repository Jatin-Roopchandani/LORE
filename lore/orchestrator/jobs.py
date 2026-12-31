"""The book job: one row per book saying where its processing stands.

Sibling to gemini_budget.py and the `jobs` table's per-unit rows: those say
what one extraction unit is doing, this says where the whole BOOK is, so a
run stopped by the daily Gemini allowance can be resumed (CLI or web) from
the saved stage and item count. Times are UTC, stored as ISO-8601 strings.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone

from lore.orchestrator.gemini_budget import GOOGLE_DAY_ZONE

UTC = timezone.utc
STALE_AFTER = timedelta(seconds=120)

class JobRefused(Exception):
    """A job will not start: a live runner, or the allowance has not reset."""


RUNNING = "running"
WAITING_QUOTA = "waiting_quota"
# Waiting for the nightly processing window (lore.orchestrator.schedule): the
# book is queued and starts by itself at `resumable_at`, unless urgent.
WAITING_WINDOW = "waiting_window"
# Multi mode: the user's Gemini key is missing or was refused. Paused, not
# failed: Continue resumes it (no reset to wait for) once a key works.
WAITING_KEY = "waiting_key"
FAILED = "failed"
DONE = "done"
IDLE = "idle"


@dataclass(frozen=True)
class BookJob:
    book_id: str
    stage: str
    state: str  # running, waiting_quota, waiting_key, failed, done or idle
    done_items: int
    total_items: int
    stopped_reason: str | None
    resumable_at: datetime | None  # UTC; set only when waiting_quota
    updated_at: datetime  # UTC
    # Short pauses in a row with no progress between them (a provider that
    # could not be reached, or its per-minute limit); 0 for a daily wait.
    retries: int = 0
    # "Start now" (from the UI): run outside the nightly processing window too.
    urgent: bool = False

    @property
    def short_pause(self) -> bool:
        """Waiting a few minutes (not for the daily reset): Continue may go now."""
        return self.state == WAITING_QUOTA and self.retries > 0

    @property
    def auto_resumes(self) -> bool:
        """LORE continues this book on its own at `resumable_at`."""
        return self.state in (WAITING_QUOTA, WAITING_WINDOW) and self.resumable_at is not None


_COLS = ("book_id, stage, state, done_items, total_items,"
         " stopped_reason, resumable_at, updated_at, retries, urgent")


def _aware(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("a timezone-aware datetime is required, not a naive one")
    return now.astimezone(UTC)


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


def _from_iso(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def _row(r: tuple) -> BookJob:
    return BookJob(r[0], r[1], r[2], int(r[3]), int(r[4]), r[5],
                   _from_iso(r[6]), _from_iso(r[7]), int(r[8] or 0),
                   bool(r[9]))


def get_job(conn: sqlite3.Connection, book_id: str) -> BookJob | None:
    r = conn.execute(f"SELECT {_COLS} FROM book_jobs WHERE book_id = ?",
                     (book_id,)).fetchone()
    return _row(r) if r else None


def list_jobs(conn: sqlite3.Connection) -> list[BookJob]:
    return [_row(r) for r in conn.execute(
        f"SELECT {_COLS} FROM book_jobs ORDER BY book_id")]


def next_reset_utc(now: datetime | None = None) -> datetime:
    """The next midnight Pacific (Google's free-tier reset), in UTC.

    Uses gemini_budget's zone. Built from the Pacific calendar date, not
    "now + 24h", so the 23- and 25-hour days around a DST change are right.
    """
    moment = _aware(now).astimezone(GOOGLE_DAY_ZONE)
    midnight = datetime.combine(moment.date() + timedelta(days=1), time(0),
                                tzinfo=GOOGLE_DAY_ZONE)
    return midnight.astimezone(UTC)


def _write(conn: sqlite3.Connection, book_id: str, sql: str, params: tuple) -> None:
    with conn:
        conn.execute(sql, params)


def _guarded_upsert(conn: sqlite3.Connection, sql: str, params: tuple,
                    cutoff: str | None) -> None:
    """Run an upsert whose DO UPDATE has a `WHERE` taking one `cutoff`
    parameter last; no row changed means a fresh running row won."""
    with conn:
        cur = conn.execute(sql, params + ((cutoff,) if cutoff else ()))
    if cur.rowcount == 0:
        raise JobRefused("a job is already running for this book")


def start_job(conn: sqlite3.Connection, book_id: str, stage: str, total: int,
              done: int = 0, *, now: datetime | None = None,
              guard: bool = True) -> BookJob:
    """Enter `stage` as running (creating the row if needed); clears any stop.

    Atomic: with `guard`, a fresh `running` row (heartbeat within
    STALE_AFTER) is never overwritten; JobRefused is raised instead. The
    holder of a claim (see claim_job) passes guard=False.
    """
    moment = _aware(now)
    ts = _iso(moment)
    sql = ("INSERT INTO book_jobs (book_id, stage, state, done_items,"
           " total_items, stopped_reason, resumable_at, updated_at)"
           " VALUES (?, ?, 'running', ?, ?, NULL, NULL, ?)"
           " ON CONFLICT(book_id) DO UPDATE SET stage = excluded.stage,"
           " state = 'running', done_items = excluded.done_items,"
           " total_items = excluded.total_items, stopped_reason = NULL,"
           " resumable_at = NULL, updated_at = excluded.updated_at")
    params = (book_id, stage, done, total, ts)
    if guard:
        _guarded_upsert(
            conn, sql + " WHERE book_jobs.state != 'running'"
            " OR book_jobs.updated_at < ?", params, _iso(moment - STALE_AFTER))
    else:
        with conn:
            conn.execute(sql, params)
    return get_job(conn, book_id)


def claim_job(conn: sqlite3.Connection, book_id: str, *,
              now: datetime | None = None) -> BookJob:
    """Mark the book running (fresh heartbeat), keeping its saved stage and
    counts, or creating the row at the first stage. Atomic like start_job."""
    moment = _aware(now)
    _guarded_upsert(
        conn,
        "INSERT INTO book_jobs (book_id, stage, state, done_items,"
        " total_items, stopped_reason, resumable_at, updated_at)"
        " VALUES (?, 'chunk', 'running', 0, 0, NULL, NULL, ?)"
        " ON CONFLICT(book_id) DO UPDATE SET state = 'running',"
        " stopped_reason = NULL, resumable_at = NULL,"
        " updated_at = excluded.updated_at"
        " WHERE book_jobs.state != 'running' OR book_jobs.updated_at < ?",
        (book_id, _iso(moment)), _iso(moment - STALE_AFTER))
    return get_job(conn, book_id)


def provider_of(conn: sqlite3.Connection, book_id: str) -> str | None:
    """The provider the book's latest run used (gemini, anthropic, openai)."""
    r = conn.execute("SELECT provider FROM book_jobs WHERE book_id = ?",
                     (book_id,)).fetchone()
    return r[0] if r else None


def providers_of(conn: sqlite3.Connection) -> dict[str, str | None]:
    return dict(conn.execute("SELECT book_id, provider FROM book_jobs"))


def set_provider(conn: sqlite3.Connection, book_id: str, provider: str | None) -> None:
    with conn:
        conn.execute("UPDATE book_jobs SET provider = ? WHERE book_id = ?",
                     (provider, book_id))


def stop_switch(conn: sqlite3.Connection, book_id: str, reason: str, *,
                now: datetime | None = None) -> None:
    """Stopped at a safe point because the user switched provider: idle, so
    Continue (or the worker's requeue) resumes it with no reset to wait for.
    Also how a book that kept failing to reach its provider ends up: waiting
    for Continue, with a fresh run of short pauses ahead of it."""
    _write(conn, book_id,
           "UPDATE book_jobs SET state = 'idle', stopped_reason = ?,"
           " resumable_at = NULL, retries = 0, updated_at = ? WHERE book_id = ?",
           (reason, _iso(_aware(now)), book_id))


def needs_reload(conn: sqlite3.Connection, book_id: str) -> bool:
    """True when disambiguation answers were saved but not yet loaded."""
    r = conn.execute("SELECT needs_reload FROM book_jobs WHERE book_id = ?",
                     (book_id,)).fetchone()
    return bool(r and r[0])


def set_needs_reload(conn: sqlite3.Connection, book_id: str,
                     value: bool = True) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET needs_reload = ? WHERE book_id = ?",
           (1 if value else 0, book_id))


def move_target(conn: sqlite3.Connection, book_id: str) -> int | None:
    """The world an unfinished move is heading for; None when the job is not
    a move (or the move is finished)."""
    r = conn.execute("SELECT move_world_id FROM book_jobs WHERE book_id = ?",
                     (book_id,)).fetchone()
    return r[0] if r and r[0] is not None else None


def set_move_target(conn: sqlite3.Connection, book_id: str,
                    world_id: int | None) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET move_world_id = ? WHERE book_id = ?",
           (world_id, book_id))


def advance(conn: sqlite3.Connection, book_id: str, done: int, *,
            now: datetime | None = None) -> None:
    """Record progress within the stage (an absolute count); also a heartbeat.
    The stage's first report also starts its clock (lore.orchestrator.plan)."""
    ts = _iso(_aware(now))
    _write(conn, book_id,
           "UPDATE book_jobs SET done_items = ?, updated_at = ?,"
           " stage_started_at = COALESCE(stage_started_at, ?),"
           " stage_base = COALESCE(stage_base, ?) WHERE book_id = ?",
           (done, ts, ts, done, book_id))


def reset_stage_clock(conn: sqlite3.Connection, book_id: str) -> None:
    """A stage starts (or resumes): its clock starts at its first report."""
    _write(conn, book_id,
           "UPDATE book_jobs SET stage_started_at = NULL, stage_base = NULL"
           " WHERE book_id = ?", (book_id,))


def set_progress(conn: sqlite3.Connection, book_id: str, done: int, total: int, *,
                 now: datetime | None = None) -> None:
    """A stage that learns its item count only once under way (the load):
    both counts at once."""
    _write(conn, book_id,
           "UPDATE book_jobs SET done_items = ?, total_items = ?, updated_at = ?"
           " WHERE book_id = ?", (done, total, _iso(_aware(now)), book_id))


def heartbeat(conn: sqlite3.Connection, book_id: str, *,
              now: datetime | None = None) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET updated_at = ? WHERE book_id = ?",
           (_iso(_aware(now)), book_id))


def finish_stage(conn: sqlite3.Connection, book_id: str, next_stage: str, *,
                 now: datetime | None = None, keep_running: bool = False) -> None:
    """The stage is complete: the job moves to the start of `next_stage`.

    `keep_running`: the runner goes straight on to that stage and still owns
    the row, so it stays `running` (fresh heartbeat) -- parked `idle`, another
    runner could claim it in the gap between two stages."""
    _write(conn, book_id,
           "UPDATE book_jobs SET stage = ?, state = ?, done_items = 0,"
           " total_items = 0, stopped_reason = NULL, resumable_at = NULL,"
           " updated_at = ? WHERE book_id = ?",
           (next_stage, RUNNING if keep_running else IDLE, _iso(_aware(now)), book_id))


def stop_quota(conn: sqlite3.Connection, book_id: str, reason: str, *,
               now: datetime | None = None, resume_at: datetime | None = None,
               retries: int = 0) -> None:
    """Paused until `resume_at` (default: the daily reset), when LORE resumes
    it on its own. `retries` > 0 marks a short pause (see BookJob.retries)."""
    moment = _aware(now)
    when = _aware(resume_at) if resume_at is not None else next_reset_utc(moment)
    _write(conn, book_id,
           "UPDATE book_jobs SET state = 'waiting_quota', stopped_reason = ?,"
           " resumable_at = ?, retries = ?, updated_at = ? WHERE book_id = ?",
           (reason, _iso(when), retries, _iso(moment), book_id))


def wait_window(conn: sqlite3.Connection, book_id: str, reason: str, *,
                now: datetime | None = None, resume_at: datetime) -> None:
    """Park a book until the nightly processing window opens at `resume_at`.

    Creates the row when the book was never started (stage `extract`), and
    keeps its stage and item counts when it stopped at a checkpoint. `urgent`
    is preserved: a "start now" book is not parked here by the pipeline.
    """
    moment = _aware(now)
    _write(conn, book_id,
           "INSERT INTO book_jobs (book_id, stage, state, done_items, total_items,"
           " stopped_reason, resumable_at, updated_at)"
           " VALUES (?, 'extract', 'waiting_window', 0, 0, ?, ?, ?)"
           " ON CONFLICT(book_id) DO UPDATE SET state = 'waiting_window',"
           " stopped_reason = excluded.stopped_reason,"
           " resumable_at = excluded.resumable_at,"
           " updated_at = excluded.updated_at"
           " WHERE book_jobs.state != 'done'",
           (book_id, reason, _iso(_aware(resume_at)), _iso(moment)))


def set_resumable_at(conn: sqlite3.Connection, book_id: str,
                     when: datetime, *, now: datetime | None = None) -> None:
    """Move a waiting job's next start to `when` (e.g. the next window)."""
    _write(conn, book_id,
           "UPDATE book_jobs SET resumable_at = ?, updated_at = ?"
           " WHERE book_id = ? AND state IN ('waiting_quota', 'waiting_window')",
           (_iso(_aware(when)), _iso(_aware(now)), book_id))


def set_urgent(conn: sqlite3.Connection, book_id: str, value: bool = True, *,
               now: datetime | None = None) -> None:
    """Mark the book "start now": the window scheduler lets it run outside the
    nightly window. Creates an idle row for a book that was never processed."""
    moment = _aware(now)
    _write(conn, book_id,
           "INSERT INTO book_jobs (book_id, stage, state, done_items, total_items,"
           " stopped_reason, resumable_at, updated_at, urgent)"
           " VALUES (?, 'extract', 'idle', 0, 0, NULL, NULL, ?, ?)"
           " ON CONFLICT(book_id) DO UPDATE SET urgent = excluded.urgent,"
           " updated_at = excluded.updated_at",
           (book_id, _iso(moment), 1 if value else 0))


def stop_key(conn: sqlite3.Connection, book_id: str, reason: str, *,
             now: datetime | None = None) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET state = 'waiting_key', stopped_reason = ?,"
           " resumable_at = NULL, updated_at = ? WHERE book_id = ?",
           (reason, _iso(_aware(now)), book_id))


def fail(conn: sqlite3.Connection, book_id: str, reason: str, *,
         now: datetime | None = None) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET state = 'failed', stopped_reason = ?,"
           " resumable_at = NULL, updated_at = ? WHERE book_id = ?",
           (reason, _iso(_aware(now)), book_id))


def set_stage(conn: sqlite3.Connection, book_id: str, stage: str) -> None:
    """Move a stopped job back to `stage`: Continue resumes there. Used when
    a later stage found extraction units that must be redone."""
    _write(conn, book_id,
           "UPDATE book_jobs SET stage = ?, done_items = 0, total_items = 0"
           " WHERE book_id = ?", (stage, book_id))


def done(conn: sqlite3.Connection, book_id: str, *,
         now: datetime | None = None) -> None:
    _write(conn, book_id,
           "UPDATE book_jobs SET stage = 'ready', state = 'done',"
           " stopped_reason = NULL, resumable_at = NULL, move_world_id = NULL,"
           " retries = 0, urgent = 0, updated_at = ?"
           " WHERE book_id = ?", (_iso(_aware(now)), book_id))


def is_fresh(job: BookJob, now: datetime) -> bool:
    return job.state == RUNNING and _aware(now) - job.updated_at < STALE_AFTER


def recover_stale(conn: sqlite3.Connection, now: datetime | None = None,
                  max_age: timedelta = STALE_AFTER) -> list[str]:
    """Running rows with no heartbeat for `max_age` become idle: interrupted.

    Returns the recovered book ids. Continue resumes them with no reset wait.
    """
    moment = _aware(now)
    cutoff = _iso(moment - max_age)
    ids = [r[0] for r in conn.execute(
        "SELECT book_id FROM book_jobs WHERE state = 'running'"
        " AND updated_at <= ? ORDER BY book_id", (cutoff,))]
    with conn:
        for book_id in ids:
            conn.execute(
                "UPDATE book_jobs SET state = 'idle',"
                " stopped_reason = 'interrupted', updated_at = ?"
                " WHERE book_id = ?", (_iso(moment), book_id))
    return ids


def can_continue(job: BookJob | None, now: datetime | None = None, *,
                 now_start: bool = False) -> tuple[bool, str]:
    """Whether Continue (or Process, with no job yet) may start now, and why not.
    `now_start` is the "Şimdi başlat" override, which also passes the window."""
    moment = _aware(now)
    if job is None:
        return True, ""
    if job.state == RUNNING and is_fresh(job, moment):
        return False, "bu kitap için zaten çalışan bir iş var"
    if job.state == DONE:
        return False, "bu kitap zaten işlendi"
    if (job.state == WAITING_WINDOW and job.resumable_at and moment < job.resumable_at
            and not job.urgent and not now_start):
        local = job.resumable_at.astimezone().strftime("%H:%M")
        return False, f"işleme gece penceresini bekliyor: {local} (yerel saat)"
    if (job.state == WAITING_QUOTA and job.resumable_at and moment < job.resumable_at
            and not job.short_pause):  # a short pause: Continue means "now"
        local = job.resumable_at.astimezone().strftime("%H:%M")
        return False, f"Gemini kotası {local} (yerel saat) itibarıyla yenilenir"
    return True, ""

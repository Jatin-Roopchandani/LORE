"""Rebuilding a book's graph from its saved extraction, as a resumable job.

A rebuild is the book's own stages from `load` on: the graph is loaded again
from the cached extraction (no extraction request is made, and the resolver's
adjudication and disambiguation answers are cached), new name questions are
asked and applied (`disambiguate`), the story beats are re-linked from their
cache, and the codex of the book's world is written again for every entity
whose evidence changed (`codex`). It brings a book processed by an older LORE
up to the current resolution rules.

Nothing new is remembered on the job row: `prepare_rebuild` parks the job at
`load` and claims it, and `run_book` with the ordinary stages resumes there.
So an interrupted rebuild is continued by a plain Continue, exactly like an
interrupted first processing that had reached `load`.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from lore.orchestrator import jobs
from lore.orchestrator.pipeline import STAGES, JobRefused, wall_clock

REBUILD_FROM = "load"


def can_rebuild(conn: sqlite3.Connection, book_id: str, job: jobs.BookJob | None,
                now: datetime) -> tuple[bool, str]:
    """Whether the book's graph may be rebuilt now, and why not.

    The book must have been extracted (it was graphed, or its job got as far
    as `load`); nothing may be running for it; a move under way must finish
    as a move; and a book paused until the daily reset waits for it."""
    if job is not None and jobs.is_fresh(job, now):
        return False, "a job is already running for this book"
    if jobs.move_target(conn, book_id) is not None and job is not None \
            and job.state != jobs.DONE:
        return False, "this book is being moved to another world; continue the move first"
    row = conn.execute("SELECT status FROM books WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        return False, f"no book with id {book_id!r}"
    reached_load = (job is not None and job.stage in STAGES
                    and STAGES.index(job.stage) >= STAGES.index(REBUILD_FROM))
    if row[0] != "graphed" and not reached_load:
        return False, "this book has not been processed yet; process it first"
    if job is not None and job.state != jobs.DONE:
        ok, why = jobs.can_continue(job, now)
        if not ok:
            return False, why
    return True, ""


def prepare_rebuild(conn: sqlite3.Connection, book_id: str, *,
                    now: datetime | None = None) -> None:
    """Park the book's job at `load` and claim it (running, fresh heartbeat):
    call `run_book` with `claimed=True` and the ordinary stages next. Raises
    JobRefused, changing nothing, when `can_rebuild` says no, or when another
    runner claims the row first."""
    moment = now or wall_clock()
    job = jobs.get_job(conn, book_id)
    ok, why = can_rebuild(conn, book_id, job, moment)
    if not ok:
        raise JobRefused(why)
    if job is None:  # graphed before book jobs existed: a row to park
        jobs.start_job(conn, book_id, REBUILD_FROM, 0, now=moment, guard=False)
        jobs.finish_stage(conn, book_id, REBUILD_FROM, now=moment)
    jobs.claim_job(conn, book_id, now=moment)
    # Claimed first, so a refused claim parks nothing; then at `load`, still
    # running (the runner owns the row from here).
    jobs.finish_stage(conn, book_id, REBUILD_FROM, now=moment, keep_running=True)

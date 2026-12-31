"""The nightly processing window (00:05-08:00 Europe/Istanbul by default).

Covers the pure boundary arithmetic (00:04/00:05/07:59/08:00:00 and midnight),
the env overrides, the queueing of normal jobs outside the window, the safe
pause at 08:00 keeping stage/item progress, the "Şimdi başlat" override, and
resuming at 00:05 in local mode and the worker."""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from lore.central import queue
from lore.central.models import Job
from lore.config import LoreConfig, ProcessingWindowConfig
from lore.db.sqlite import open_db
from lore.orchestrator import jobs, schedule
from lore.orchestrator.pipeline import run_book
from lore.tenancy import config_for
from lore.web.app import create_app
from lore.worker import Worker
from tests.central_fixtures import central_sessions
from tests.mcp_fixtures import build_store_triple
from tests.test_web_books import FakeStage, _job, _wait_done
from tests.test_worker import book_job, enqueue, library

pytestmark = pytest.mark.processing_window

UTC = timezone.utc
IST = ZoneInfo("Europe/Istanbul")


def ist(day: date, hour: int, minute: int = 0, second: int = 0) -> datetime:
    """An Istanbul wall-clock moment as an aware UTC datetime."""
    return datetime(day.year, day.month, day.day, hour, minute, second,
                    tzinfo=IST).astimezone(UTC)


DAY = date(2026, 12, 31)


def window(**kw) -> ProcessingWindowConfig:
    return ProcessingWindowConfig(**kw)


# --- pure schedule arithmetic -------------------------------------------------

def test_boundaries_around_the_default_window() -> None:
    w = window()
    assert schedule.in_window(ist(DAY, 0, 4, 59), w) is False   # 00:04
    assert schedule.in_window(ist(DAY, 0, 5), w) is True        # 00:05 inclusive
    assert schedule.in_window(ist(DAY, 7, 59, 59), w) is True   # 07:59
    assert schedule.in_window(ist(DAY, 8, 0), w) is False       # 08:00 exclusive
    assert schedule.in_window(ist(DAY, 15, 0), w) is False      # midday
    assert schedule.in_window(ist(DAY, 23, 59, 59), w) is False


def test_midnight_transition_from_before_to_after_the_window() -> None:
    w = window()
    before = ist(date(2026, 12, 30), 23, 59, 59)
    after = ist(date(2026, 12, 31), 0, 4)
    opening = ist(date(2026, 12, 31), 0, 5)
    assert not schedule.in_window(before, w)
    assert not schedule.in_window(after, w)
    assert schedule.in_window(opening, w)
    # at 23:59:59 the next opening is 00:05 the next day (05 minutes later)
    assert schedule.next_window_start(
        LoreConfig(processing_window=w), before) == opening


def test_next_start_and_deadline_boundaries() -> None:
    cfg = LoreConfig(processing_window=window())
    assert schedule.next_window_start(cfg, ist(DAY, 0, 4)) == ist(DAY, 0, 5)
    assert schedule.next_window_start(cfg, ist(DAY, 7, 59)) == ist(DAY, 7, 59)
    assert schedule.next_window_start(cfg, ist(DAY, 8, 0)) == ist(DAY + timedelta(days=1), 0, 5)
    assert schedule.next_window_start(cfg, ist(DAY, 15, 0)) == ist(DAY + timedelta(days=1), 0, 5)
    assert schedule.window_deadline(cfg, ist(DAY, 0, 4)) is None
    assert schedule.window_deadline(cfg, ist(DAY, 0, 5)) == ist(DAY, 8, 0)
    assert schedule.window_deadline(cfg, ist(DAY, 7, 59)) == ist(DAY, 8, 0)
    assert schedule.window_deadline(cfg, ist(DAY, 8, 0)) is None


def test_window_across_midnight() -> None:
    w = window(start="22:00", end="06:00")
    assert schedule.in_window(ist(DAY, 21, 59), w) is False
    assert schedule.in_window(ist(DAY, 22, 0), w) is True
    assert schedule.in_window(ist(DAY, 0, 0), w) is True
    assert schedule.in_window(ist(DAY, 5, 59), w) is True
    assert schedule.in_window(ist(DAY, 6, 0), w) is False
    cfg = LoreConfig(processing_window=w)
    assert schedule.next_window_start(cfg, ist(DAY, 2, 0)) == ist(DAY, 2, 0)  # open
    assert schedule.window_deadline(cfg, ist(DAY, 23, 0)) == \
        ist(DAY + timedelta(days=1), 6, 0)


def test_disabled_window_is_always_open() -> None:
    cfg = LoreConfig(processing_window=window(enabled=False))
    moment = ist(DAY, 15, 0)
    assert schedule.open_for(cfg, moment) is True
    assert schedule.window_deadline(cfg, moment) is None
    assert schedule.next_window_start(cfg, moment) == moment
    assert schedule.should_wait(cfg, moment) is False


def test_env_overrides_disable_and_change_the_window(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("LORE_PROCESSING_WINDOW", "off")
    cfg = LoreConfig.load(tmp_path / "absent.toml")
    assert cfg.processing_window.enabled is False

    monkeypatch.setenv("LORE_PROCESSING_WINDOW", "01:30-05:45")
    monkeypatch.setenv("LORE_PROCESSING_WINDOW_TZ", "UTC")
    cfg = LoreConfig.load(tmp_path / "absent.toml")
    assert cfg.processing_window.model_dump() == {
        "enabled": True, "timezone": "UTC", "start": "01:30", "end": "05:45"}

    monkeypatch.delenv("LORE_PROCESSING_WINDOW")
    monkeypatch.setenv("LORE_PROCESSING_WINDOW_ENABLED", "0")
    cfg = LoreConfig.load(tmp_path / "absent.toml")
    assert cfg.processing_window.enabled is False

    monkeypatch.setenv("LORE_PROCESSING_WINDOW_ENABLED", "1")
    monkeypatch.setenv("LORE_PROCESSING_WINDOW_START", "23:00")
    monkeypatch.setenv("LORE_PROCESSING_WINDOW_END", "02:00")
    monkeypatch.setenv("LORE_PROCESSING_WINDOW_TZ", "Europe/Istanbul")
    cfg = LoreConfig.load(tmp_path / "absent.toml")
    assert (cfg.processing_window.enabled, cfg.processing_window.start,
            cfg.processing_window.end) == (True, "23:00", "02:00")


def test_invalid_window_settings_are_refused() -> None:
    with pytest.raises(ValueError):
        ProcessingWindowConfig(start="25:00")
    with pytest.raises(ValueError):
        ProcessingWindowConfig(timezone="Mars/Olympus")


# --- jobs row: waiting_window + urgent ---------------------------------------

def test_wait_window_preserves_stage_counts_and_can_continue(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "lore.db")
    conn.execute("INSERT INTO books (id, title, file_path) VALUES ('b1','B','/x')")
    conn.commit()
    jobs.start_job(conn, "b1", "extract", 10, done=4, now=ist(DAY, 7, 0))
    resume_at = ist(DAY + timedelta(days=1), 0, 5)
    jobs.wait_window(conn, "b1", "night", now=ist(DAY, 8, 0), resume_at=resume_at)
    row = jobs.get_job(conn, "b1")
    assert (row.state, row.stage, row.done_items, row.total_items) == (
        jobs.WAITING_WINDOW, "extract", 4, 10)
    assert row.resumable_at == resume_at and row.auto_resumes
    assert not jobs.can_continue(row, ist(DAY, 9, 0))[0]
    assert jobs.can_continue(row, resume_at)[0]
    assert jobs.can_continue(row, ist(DAY, 9, 0), now_start=True)[0]

    jobs.set_urgent(conn, "b1", True, now=ist(DAY, 9, 0))
    row = jobs.get_job(conn, "b1")
    assert row.urgent is True
    assert jobs.can_continue(row, ist(DAY, 9, 0))[0]
    jobs.done(conn, "b1", now=ist(DAY, 9, 1))
    assert jobs.get_job(conn, "b1").urgent is False
    conn.close()


def test_wait_window_creates_a_row_for_a_never_started_book(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "lore.db")
    conn.execute("INSERT INTO books (id, title, file_path) VALUES ('b1','B','/x')")
    conn.commit()
    resume_at = ist(DAY + timedelta(days=1), 0, 5)
    jobs.wait_window(conn, "b1", "night", now=ist(DAY, 15, 0), resume_at=resume_at)
    row = jobs.get_job(conn, "b1")
    assert (row.state, row.stage, row.resumable_at, row.urgent) == (
        jobs.WAITING_WINDOW, "extract", resume_at, False)
    conn.close()


# --- pipeline: pause at 08:00, resume at 00:05 --------------------------------

class WindowStage:
    """Advance `items` only while the window is open, checking before each."""

    def __init__(self, name: str, items: int, clock: dict, request_at: int | None = None) -> None:
        self.name, self.items, self.clock = name, items, clock
        self.request_at = request_at
        self.runs = 0
        self.done = 0

    def total(self, ctx):
        return self.items

    def run(self, ctx, job_ctl):
        self.runs += 1
        job_ctl.advance(self.done)
        while self.done < self.items:
            job_ctl.spend_check()
            self.done += 1
            job_ctl.advance(self.done)
            if self.done == self.request_at:
                # time passes mid-stage: the next check is at 08:00
                self.clock["now"] = ist(DAY, 8, 0)


def test_a_running_book_stops_at_0800_keeping_progress_and_resumes_at_0005(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "lore.db")
    conn.execute("INSERT INTO books (id, title, file_path) VALUES ('b1','B','/x')")
    conn.commit()
    cfg = LoreConfig(data_dir=tmp_path)
    clock = {"now": ist(DAY, 7, 59)}
    stage = WindowStage("extract", 5, clock, request_at=2)
    job = run_book(conn, cfg, "b1", [stage], clock=lambda: clock["now"])
    assert job.state == jobs.WAITING_WINDOW
    assert (job.stage, job.done_items, job.total_items) == ("extract", 2, 5)
    assert job.resumable_at == ist(DAY + timedelta(days=1), 0, 5)
    assert stage.done == 2

    # Still closed at 09:00 and 23:59: nothing runs.
    clock["now"] = ist(DAY, 9, 0)
    with pytest.raises(jobs.JobRefused):
        run_book(conn, cfg, "b1", [stage], clock=lambda: clock["now"])
    assert stage.runs == 1

    # At 00:05 the next night it carries on from item 3.
    clock["now"] = ist(DAY + timedelta(days=1), 0, 5)
    job = run_book(conn, cfg, "b1", [stage], clock=lambda: clock["now"])
    assert job.state == jobs.DONE
    assert stage.runs == 2 and stage.done == 5
    conn.close()


def test_a_stage_boundary_at_0800_waits_for_the_next_night(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "lore.db")
    conn.execute("INSERT INTO books (id, title, file_path) VALUES ('b1','B','/x')")
    conn.commit()
    cfg = LoreConfig(data_dir=tmp_path)
    clock = {"now": ist(DAY, 7, 59, 30)}
    ran = []

    class MoveClock:
        name = "extract"

        def total(self, ctx):
            return 1

        def run(self, ctx, job_ctl):
            ran.append(self.name)
            job_ctl.advance(1)
            clock["now"] = ist(DAY, 8, 0)  # stage finishes just after 08:00

    class Next:
        name = "load"

        def total(self, ctx):
            return 1

        def run(self, ctx, job_ctl):
            ran.append(self.name)
            job_ctl.advance(1)

    job = run_book(conn, cfg, "b1", [MoveClock(), Next()],
                   clock=lambda: clock["now"])
    assert ran == ["extract"]
    assert job.state == jobs.WAITING_WINDOW
    # finish_stage names the next pipeline stage; its work (done_items) starts at 0.
    assert (job.stage, job.done_items) == ("remove", 0)
    assert job.resumable_at == ist(DAY + timedelta(days=1), 0, 5)

    # At 00:05 the next stage runs; the finished one is not entered again.
    clock["now"] = ist(DAY + timedelta(days=1), 0, 5)
    job = run_book(conn, cfg, "b1", [MoveClock(), Next()],
                   clock=lambda: clock["now"])
    assert job.state == jobs.DONE and ran == ["extract", "load"]
    conn.close()


def test_urgent_book_runs_outside_the_window(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "lore.db")
    conn.execute("INSERT INTO books (id, title, file_path) VALUES ('b1','B','/x')")
    conn.commit()
    cfg = LoreConfig(data_dir=tmp_path)
    jobs.set_urgent(conn, "b1", True, now=ist(DAY, 15, 0))
    clock = {"now": ist(DAY, 15, 0)}
    stage = WindowStage("extract", 2, clock)
    job = run_book(conn, cfg, "b1", [stage], clock=lambda: clock["now"])
    assert job.state == jobs.DONE
    assert stage.done == 2 and jobs.get_job(conn, "b1").urgent is False
    conn.close()


# --- local web app: queue outside window, sweep at 00:05, start now -----------

def _local_config(tmp_path: Path) -> LoreConfig:
    return build_store_triple(tmp_path, books=[("b1", "Book One")],
                              chunks=[("c1", "b1", 1)])


def _resume(app):
    while not hasattr(app, "state"):
        app = app.app
    return app.state.resume_due()


def test_local_continue_outside_window_waits_and_sweep_starts_at_0005(tmp_path: Path) -> None:
    cfg = _local_config(tmp_path)
    ran = []

    class Clock:
        now = ist(DAY, 15, 0)

        def __call__(self):
            return self.now

    clock = Clock()
    stages = [FakeStage("extract", ran=ran)]
    app = create_app(cfg, stages_factory=lambda c: stages,
                     clock=clock, auto_resume=True)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    r = client.post("/api/books/b1/continue")
    assert r.status_code == 202
    body = r.json()
    assert body["waiting"] is True
    assert body["resumable_at"] == ist(DAY + timedelta(days=1), 0, 5).isoformat()
    row = _job(cfg)
    assert row.state == jobs.WAITING_WINDOW and ran == []
    assert client.get("/api/books").json()["books"][0]["job"]["state"] == "waiting_window"

    # At 23:59 still waiting; the sweep does not start it.
    clock.now = ist(DAY, 23, 59)
    assert _resume(app) is None and ran == []
    # At 00:05 the sweep picks it up and it finishes.
    clock.now = ist(DAY + timedelta(days=1), 0, 5)
    assert _resume(app) == "b1"
    assert _wait_done(cfg).state == jobs.DONE
    assert ran == ["b1"]


def test_local_start_now_runs_immediately_outside_the_window(tmp_path: Path) -> None:
    cfg = _local_config(tmp_path)
    ran = []
    app = create_app(cfg, stages_factory=lambda c: [FakeStage("extract", ran=ran)],
                     clock=lambda: ist(DAY, 15, 0), auto_resume=True)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    r = client.post("/api/books/b1/start-now")
    assert r.status_code == 202 and r.json() == {"started": True, "urgent": True}
    assert _wait_done(cfg).state == jobs.DONE
    assert ran == ["b1"]


def test_local_start_now_wakes_a_book_waiting_for_the_window(tmp_path: Path) -> None:
    cfg = _local_config(tmp_path)
    ran = []
    app = create_app(cfg, stages_factory=lambda c: [FakeStage("extract", ran=ran)],
                     clock=lambda: ist(DAY, 15, 0), auto_resume=True)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    assert client.post("/api/books/b1/continue").json()["waiting"] is True
    assert _job(cfg).state == jobs.WAITING_WINDOW
    assert client.post("/api/books/b1/start-now").status_code == 202
    assert _wait_done(cfg).state == jobs.DONE
    assert ran == ["b1"]


def test_local_sweep_holds_a_due_quota_pause_until_the_window(tmp_path: Path) -> None:
    cfg = _local_config(tmp_path)
    conn = open_db(cfg.sqlite_path)
    jobs.start_job(conn, "b1", "extract", 10, done=4, now=ist(DAY, 7, 0))
    jobs.stop_quota(conn, "b1", "daily reset", now=ist(DAY, 7, 0),
                    resume_at=ist(DAY, 9, 0))
    conn.close()
    ran = []
    app = create_app(cfg, stages_factory=lambda c: [FakeStage("extract", ran=ran)],
                     clock=lambda: ist(DAY, 10, 0), auto_resume=True)
    assert _resume(app) is None
    row = _job(cfg)
    assert row.state == jobs.WAITING_WINDOW
    assert row.resumable_at == ist(DAY + timedelta(days=1), 0, 5)
    assert ran == []


# --- worker (multi mode): queue outside window, start now, safe pause --------

@pytest.fixture
def base(tmp_path: Path) -> LoreConfig:
    return LoreConfig(data_dir=tmp_path / "root")


@pytest.fixture
def sessions(tmp_path: Path):
    return central_sessions(tmp_path, users=("alice", "bob"))[0]


class WStage:
    name = "extract"

    def __init__(self, items: int, clock: dict | None = None,
                 request_at: int | None = None) -> None:
        self.items, self.clock, self.request_at = items, clock, request_at
        self.runs = 0
        self.done = 0

    def total(self, ctx):
        return self.items

    def run(self, ctx, job_ctl):
        self.runs += 1
        job_ctl.advance(self.done)
        while self.done < self.items:
            job_ctl.spend_check()
            self.done += 1
            job_ctl.advance(self.done)
            if self.clock is not None and self.done == self.request_at:
                if isinstance(self.clock, dict):
                    self.clock["now"] = ist(DAY, 8, 0)
                else:
                    self.clock.now = ist(DAY, 8, 0)


class WClock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _central(sessions, job_id: int) -> Job:
    with sessions() as db:
        return db.get(Job, job_id)


def test_worker_waits_outside_window_and_runs_at_0005(base, sessions) -> None:
    library(base, "alice", "b1")
    clock = WClock(ist(DAY, 15, 0))
    stage = WStage(2)
    worker = Worker(base, sessions, worker_id="w1",
                    make_stages=lambda cfg: [stage],
                    make_move_stages=lambda cfg, w: [stage],
                    clock=clock)
    job = enqueue(sessions, "alice", "b1")
    worker.run_once()
    row = book_job(base, "alice", "b1")
    assert row.state == jobs.WAITING_WINDOW and stage.runs == 0
    assert row.resumable_at == ist(DAY + timedelta(days=1), 0, 5)
    central = _central(sessions, job.id)
    assert central.state == "queued"
    assert central.not_before == row.resumable_at

    # Not claimed before its time; 23:59 still nothing.
    clock.now = ist(DAY, 23, 59)
    assert worker.run_once() is None
    # At 00:05 the worker picks it up and it finishes.
    clock.now = ist(DAY + timedelta(days=1), 0, 5)
    done = worker.run_once()
    assert done is not None and done.id == job.id and done.state == "done"
    assert stage.runs == 1 and book_job(base, "alice", "b1").state == jobs.DONE


def test_worker_urgent_book_runs_outside_window(base, sessions) -> None:
    library(base, "alice", "b1")
    conn = open_db(config_for(base, "alice").sqlite_path)
    jobs.set_urgent(conn, "b1", True, now=ist(DAY, 15, 0))
    conn.close()
    stage = WStage(1)
    clock = WClock(ist(DAY, 15, 0))
    job = enqueue(sessions, "alice", "b1")
    worker = Worker(base, sessions, worker_id="w1",
                    make_stages=lambda cfg: [stage],
                    make_move_stages=lambda cfg, w: [stage],
                    clock=clock)
    done = worker.run_once()
    assert done is not None and done.id == job.id and done.state == "done"
    assert book_job(base, "alice", "b1").state == jobs.DONE


def test_worker_pauses_at_0800_and_requeues_until_next_0005(base, sessions) -> None:
    library(base, "alice", "b1")
    clock = WClock(ist(DAY, 7, 59))
    stage = WStage(5, clock=clock, request_at=2)
    worker = Worker(base, sessions, worker_id="w1",
                    make_stages=lambda cfg: [stage],
                    make_move_stages=lambda cfg, w: [stage],
                    clock=clock)
    job = enqueue(sessions, "alice", "b1")
    worker.run_once()
    row = book_job(base, "alice", "b1")
    assert row.state == jobs.WAITING_WINDOW
    assert (row.stage, row.done_items, row.total_items) == ("extract", 2, 5)
    assert row.resumable_at == ist(DAY + timedelta(days=1), 0, 5)
    central = _central(sessions, job.id)
    assert central.state == "queued" and central.not_before == row.resumable_at
    assert stage.runs == 1 and stage.done == 2

    clock.now = ist(DAY + timedelta(days=1), 0, 5)
    done = worker.run_once()
    assert done is not None and done.state == "done"
    assert stage.runs == 2 and stage.done == 5


def test_multi_continue_outside_window_enqueues_for_the_window(base, sessions, tmp_path) -> None:
    library(base, "alice", "b1")
    from tests.auth_fixtures import ACT_AS as HEADER, ActAsClient, give_key, make_app
    give_key(sessions, "alice")
    clock = WClock(ist(DAY, 15, 0))
    app = make_app(base, sessions, stages_factory=lambda c: [], clock=clock)
    client = ActAsClient(app, sessions)
    r = client.post("/api/books/b1/continue", headers={HEADER: "alice"})
    assert r.status_code == 202
    body = r.json()
    assert body["waiting"] is True
    (job,) = [j for j in _all_jobs(sessions)]
    assert job.not_before == ist(DAY + timedelta(days=1), 0, 5)
    assert book_job(base, "alice", "b1").state == jobs.WAITING_WINDOW

    r = client.post("/api/books/b1/start-now", headers={HEADER: "alice"})
    assert r.status_code == 202 and r.json()["urgent"] is True
    assert _all_jobs(sessions)[0].not_before is None
    assert book_job(base, "alice", "b1").urgent is True


def _all_jobs(sessions):
    import sqlalchemy as sa
    with sessions() as db:
        return db.scalars(sa.select(Job).order_by(Job.id)).all()

"""Rebuilding a book's graph (lore.orchestrator.rebuild): the job is parked at
`load` and the ordinary stages run from there, from the CLI, the web app (local
and multi mode) and the worker. Fake stages: no model, no graph work."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from lore.central import queue
from lore.central.models import Job
from lore.config import LoreConfig
from lore.db.sqlite import open_db
from lore.orchestrator import jobs
from lore.orchestrator.pipeline import JobRefused, run_book
from lore.orchestrator.rebuild import can_rebuild, prepare_rebuild
from lore.tenancy import config_for
from lore.web.app import create_app
from lore.worker import Worker
from tests.central_fixtures import central_sessions

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
ORDINARY = ("chunk", "extract", "load", "disambiguate", "beats", "codex")


class Fake:
    def __init__(self, name, ran, gate=None):
        self.name, self._ran, self._gate = name, ran, gate

    def total(self, ctx):
        return 1

    def run(self, ctx, job_ctl):
        job_ctl.advance(0)
        if self._gate is not None:
            assert self._gate.wait(60)
        self._ran.append(self.name)
        job_ctl.advance(1)


def stages(ran, gate=None):
    return [Fake(n, ran, gate if n == "load" else None) for n in ORDINARY]


def _library(path, status="graphed"):
    config = LoreConfig(data_dir=path)
    conn = open_db(config.sqlite_path)
    conn.execute("INSERT INTO books (id, title, file_path, status) VALUES"
                 " ('b1', 'Book One', 'x', ?)", (status,))
    conn.commit()
    conn.close()
    return config


def _done(conn, book="b1"):
    jobs.start_job(conn, book, "codex", 1, now=NOW - timedelta(hours=1))
    jobs.done(conn, book, now=NOW - timedelta(hours=1))


@pytest.fixture
def config(tmp_path):
    return _library(tmp_path / "data")


# --- prepare_rebuild ------------------------------------------------------

def test_a_processed_book_runs_its_stages_from_load(config) -> None:
    conn = open_db(config.sqlite_path)
    _done(conn)
    prepare_rebuild(conn, "b1", now=NOW)
    job = jobs.get_job(conn, "b1")
    assert (job.stage, job.state) == ("load", jobs.RUNNING)
    ran: list = []
    final = run_book(conn, config, "b1", stages(ran), now=NOW, claimed=True)
    assert final.state == jobs.DONE
    assert ran == ["load", "disambiguate", "beats", "codex"]  # no chunk, no extract


def test_a_graphed_book_with_no_job_row_is_rebuilt(config) -> None:
    conn = open_db(config.sqlite_path)
    prepare_rebuild(conn, "b1", now=NOW)
    assert jobs.get_job(conn, "b1").stage == "load"


def test_a_running_book_is_refused_and_left_alone(config) -> None:
    conn = open_db(config.sqlite_path)
    jobs.start_job(conn, "b1", "codex", 5, now=NOW)
    with pytest.raises(JobRefused, match="already running"):
        prepare_rebuild(conn, "b1", now=NOW)
    assert jobs.get_job(conn, "b1").stage == "codex"


def test_a_book_never_processed_is_refused(tmp_path) -> None:
    config = _library(tmp_path / "data", status="chunked")
    conn = open_db(config.sqlite_path)
    with pytest.raises(JobRefused, match="not been processed"):
        prepare_rebuild(conn, "b1", now=NOW)
    jobs.start_job(conn, "b1", "extract", 5, now=NOW - timedelta(hours=1))
    jobs.fail(conn, "b1", "boom", now=NOW - timedelta(hours=1))
    with pytest.raises(JobRefused, match="not been processed"):
        prepare_rebuild(conn, "b1", now=NOW)


def test_a_book_that_failed_after_extraction_may_be_rebuilt(tmp_path) -> None:
    config = _library(tmp_path / "data", status="chunked")
    conn = open_db(config.sqlite_path)
    jobs.start_job(conn, "b1", "codex", 5, now=NOW - timedelta(hours=1))
    jobs.fail(conn, "b1", "boom", now=NOW - timedelta(hours=1))
    prepare_rebuild(conn, "b1", now=NOW)
    assert jobs.get_job(conn, "b1").stage == "load"


def test_an_unfinished_move_is_refused(config) -> None:
    conn = open_db(config.sqlite_path)
    jobs.start_job(conn, "b1", "load", 1, now=NOW - timedelta(hours=1))
    jobs.fail(conn, "b1", "boom", now=NOW - timedelta(hours=1))
    jobs.set_move_target(conn, "b1", 7)
    with pytest.raises(JobRefused, match="moved"):
        prepare_rebuild(conn, "b1", now=NOW)


def test_a_book_waiting_for_the_daily_reset_waits(config) -> None:
    conn = open_db(config.sqlite_path)
    jobs.start_job(conn, "b1", "codex", 5, now=NOW - timedelta(minutes=10))
    jobs.stop_quota(conn, "b1", "spent", now=NOW - timedelta(minutes=10))
    ok, why = can_rebuild(conn, "b1", jobs.get_job(conn, "b1"), NOW)
    assert not ok and "resets" in why


# --- the web app, local mode -----------------------------------------------

def _client(config, ran, gate=None):
    app = create_app(config, stages_factory=lambda cfg: stages(ran, gate),
                     clock=lambda: NOW)
    return TestClient(app, base_url="http://127.0.0.1:8766")


def _job(config):
    conn = open_db(config.sqlite_path)
    try:
        return jobs.get_job(conn, "b1")
    finally:
        conn.close()


def _wait(config, state=jobs.DONE):
    for _ in range(500):
        job = _job(config)
        if job is not None and job.state == state:
            return job
        time.sleep(0.02)
    raise AssertionError(f"never {state}: {_job(config)}")


def test_the_web_rebuild_runs_from_load_and_202(config) -> None:
    conn = open_db(config.sqlite_path)
    _done(conn)
    conn.close()
    ran: list = []
    r = _client(config, ran).post("/api/books/b1/rebuild")
    assert r.status_code == 202 and r.json()["started"] is True
    _wait(config)
    assert ran == ["load", "disambiguate", "beats", "codex"]


def test_the_web_refuses_a_second_rebuild_while_one_runs(config) -> None:
    gate = threading.Event()
    ran: list = []
    client = _client(config, ran, gate)
    try:
        assert client.post("/api/books/b1/rebuild").status_code == 202
        assert _job(config).state == jobs.RUNNING  # claimed before the 202
        again = client.post("/api/books/b1/rebuild")
        assert again.status_code == 409
        # Nor may Continue start the same book meanwhile.
        assert client.post("/api/books/b1/continue").status_code == 409
    finally:
        gate.set()
    _wait(config)


def test_the_web_refuses_an_unprocessed_book_and_an_unknown_one(tmp_path) -> None:
    config = _library(tmp_path / "data", status="chunked")
    client = _client(config, [])
    r = client.post("/api/books/b1/rebuild")
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_rebuildable"
    assert client.post("/api/books/nope/rebuild").status_code == 404
    assert _job(config) is None


# --- the worker (multi mode) ---------------------------------------------

def test_the_worker_rebuilds_from_the_queue_once(tmp_path) -> None:
    sessions = central_sessions(tmp_path, users=("alice",))[0]
    base = LoreConfig(data_dir=tmp_path / "root")
    cfg = _library(config_for(base, "alice").data_dir)
    assert cfg.sqlite_path == config_for(base, "alice").sqlite_path
    conn = open_db(cfg.sqlite_path)
    _done(conn)
    conn.close()
    with sessions() as s:
        job, created = queue.enqueue(s, "alice", "b1", "process", {"rebuild": True})
        # A second request finds the live job rather than queue another.
        again, fresh = queue.enqueue(s, "alice", "b1", "process", {"rebuild": True})
        assert created and not fresh and again.id == job.id
    ran: list = []
    worker = Worker(base, sessions, worker_id="w1",
                    make_stages=lambda c: stages(ran), clock=lambda: NOW,
                    heartbeat_every=0.05)
    finished = worker.run_once()
    assert (finished.state, finished.outcome) == ("done", "done")
    assert ran == ["load", "disambiguate", "beats", "codex"]
    with sessions() as s:
        assert s.get(Job, job.id).payload is None  # spent: a requeue continues


# --- the CLI ---------------------------------------------------------------

def test_lore_book_rebuild_runs_the_stages_from_load(tmp_path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from lore import cli

    config = _library(tmp_path / "data")
    conn = open_db(config.sqlite_path)
    _done(conn)
    conn.close()
    monkeypatch.setenv("LORE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    ran: list = []
    monkeypatch.setattr(cli, "rebuild_stages", lambda cfg, api_key=None: stages(ran))
    result = CliRunner().invoke(cli.app, ["book", "rebuild", "b1"])
    assert result.exit_code == 0, result.output
    assert "graph rebuilt" in result.output
    assert ran == ["load", "disambiguate", "beats", "codex"]
    # Refused while it runs: a fresh running row.
    conn = open_db(config.sqlite_path)
    jobs.start_job(conn, "b1", "codex", 1)
    conn.close()
    refused = CliRunner().invoke(cli.app, ["book", "rebuild", "b1"])
    assert refused.exit_code == 1 and "already running" in refused.output

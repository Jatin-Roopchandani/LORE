"""Suite-wide guard: no test may reach a non-local host.

Anything that needs the real network says so with @pytest.mark.network.
Loopback is allowed (Ollama and test servers bind there).
"""
import socket

import pytest

_LOCAL = {"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1"}
_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex


def _is_local(address) -> bool:
    if isinstance(address, (str, bytes)):  # a unix socket path
        return True
    return str(address[0]) in _LOCAL


@pytest.fixture(autouse=True)
def _block_remote_sockets(request, monkeypatch):
    if request.node.get_closest_marker("network"):
        return

    def guarded(self, address):
        if not _is_local(address):
            raise RuntimeError(f"network blocked in tests: connect to {address!r}")
        return _real_connect(self, address)

    def guarded_ex(self, address):
        if not _is_local(address):
            raise RuntimeError(f"network blocked in tests: connect to {address!r}")
        return _real_connect_ex(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_ex)


@pytest.fixture(autouse=True)
def _no_answer_floor(monkeypatch):
    """A request for a sign-in link is padded to a fixed time; not in tests."""
    monkeypatch.setattr("lore.auth.signin.MIN_ANSWER_SECONDS", 0)


@pytest.fixture(autouse=True)
def _prose_for_factual_answers(request, monkeypatch):
    """The writer's tests ask factual questions, so they run with prose for
    factual answers on (write.PROSE_FACTUAL, off by default since round 7).
    Mark a test `factual_default` to run with the shipped default instead."""
    if request.node.get_closest_marker("factual_default"):
        return
    from lore.query import write
    monkeypatch.setattr(write, "PROSE_FACTUAL", True)


@pytest.fixture
def ordinary_pipeline(monkeypatch):
    """Tests of the paths the story map stands in front of (deep, lenses, the
    timeline block) run with it off (storymap.STORY_MAP, on by default), so
    their questions reach those paths."""
    from lore.query import storymap
    monkeypatch.setattr(storymap, "STORY_MAP", False)


@pytest.fixture(autouse=True)
def _no_star_fetch(request, monkeypatch):
    """The hosted app asks GitHub for its star count in the background: not here."""
    if "test_stars" not in request.node.nodeid:
        monkeypatch.setattr("lore.web.stars.fetch_stars", lambda: None)


@pytest.fixture(scope="session", autouse=True)
def _legacy_tests_ignore_the_processing_window():
    """Existing tests assume a book starts when asked, whatever the wall
    clock (their fixed clocks are midday in Istanbul). The nightly window is
    on by default in production; tests that exercise it mark themselves
    `processing_window` or build the schedule directly."""
    from lore.orchestrator import schedule
    real = schedule.enabled
    schedule._real_enabled = real
    schedule.enabled = lambda config: False
    try:
        yield
    finally:
        schedule.enabled = real


@pytest.fixture(autouse=True)
def _processing_window_tests_use_the_real_schedule(request, monkeypatch):
    if not request.node.get_closest_marker("processing_window"):
        return
    from lore.orchestrator import schedule
    monkeypatch.setattr(schedule, "enabled", schedule._real_enabled)

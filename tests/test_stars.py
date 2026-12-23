"""The repository's star count on the hosted public pages: fetched in the
background, never waited for, never asked for in self-host or local mode.
No test here reaches the network: the fetch or its transport is faked."""
import threading

import httpx
from fastapi.testclient import TestClient

from lore.config import LoreConfig
from lore.web import app as web_app
from lore.web import stars
from tests.auth_fixtures import BASE_URL, make_app
from tests.central_fixtures import central_sessions
from tests.test_web_pages import static  # noqa: F401 - the fixture


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def reply(monkeypatch, response):
    seen = []

    def get(url, **kwargs):
        seen.append((url, kwargs))
        if isinstance(response, Exception):
            raise response
        response.request = httpx.Request("GET", url)
        return response

    monkeypatch.setattr(stars.httpx, "get", get)
    return seen


def test_the_count_comes_from_github_with_a_generic_user_agent(monkeypatch):
    seen = reply(monkeypatch, httpx.Response(200, json={"stargazers_count": 312}))
    assert stars.fetch_stars() == 312
    url, kwargs = seen[0]
    assert url == "https://api.github.com/repos/Jatin-Roopchandani/LORE"
    assert kwargs["headers"]["User-Agent"] == "lore-web" and kwargs["timeout"] <= 5


def test_a_failed_or_odd_reply_is_no_count(monkeypatch):
    for response in (httpx.ConnectError("down"), httpx.Response(403, json={}),
                     httpx.Response(200, text="<html>"), httpx.Response(200, json={}),
                     httpx.Response(200, json={"stargazers_count": "many"}),
                     httpx.Response(200, json=[])):
        reply(monkeypatch, response)
        assert stars.fetch_stars() is None


def test_asking_never_waits_and_the_count_is_kept_for_hours():
    release, calls, clock = threading.Event(), [], Clock()

    def fetch():
        release.wait(5)
        calls.append(1)
        return 300 + len(calls)

    count = stars.StarCount(fetch, clock)
    assert count.get() is None and count.get() is None  # still fetching: one thread
    release.set()
    count.thread.join(5)
    assert count.get() == 301 and len(calls) == 1
    clock.now = stars.FRESH_S + 1
    assert count.get() == 301  # the old one while the new one is fetched
    count.thread.join(5)
    assert count.get() == 302


def test_a_failure_keeps_the_last_count_and_waits_before_asking_again():
    results, clock = [312, None, 400], Clock()
    count = stars.StarCount(lambda: results.pop(0), clock)
    count.get()
    count.thread.join(5)
    clock.now = stars.FRESH_S + 1
    count.get()
    count.thread.join(5)
    assert count.get() == 312 and results == [400]
    clock.now += stars.RETRY_S + 1
    count.get()
    count.thread.join(5)
    assert count.get() == 400


def hosted(tmp_path, count, **kwargs):
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    app = make_app(LoreConfig(data_dir=tmp_path / "root"), sessions, star_count=count, **kwargs)
    return TestClient(app, base_url=BASE_URL, follow_redirects=False)


def test_the_public_pages_carry_the_count_once_it_is_known(tmp_path, static):  # noqa: F811
    count = stars.StarCount(lambda: 312)
    client = hosted(tmp_path, count)
    assert "lore-stars" not in client.get("/").text  # not waited for
    count.thread.join(5)
    for path in ("/", "/privacy", "/guide", "/self-hosting"):
        r = client.get(path)
        assert r.status_code == 200 and '<meta name="lore-stars" content="312">' in r.text


def test_self_host_and_local_mode_never_ask(tmp_path, static, monkeypatch):  # noqa: F811
    asked = []
    count = stars.StarCount(lambda: asked.append(1) or 312)
    selfhosted = hosted(tmp_path, count, selfhost=True)
    selfhosted.get("/")
    local = TestClient(web_app.create_app(LoreConfig(data_dir=tmp_path / "local"), star_count=count))
    local.get("/")
    assert asked == [] and count.thread is None

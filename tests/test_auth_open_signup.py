"""Sign-up is open by default: a new person gets an account by Google, GitHub or
an emailed link, with no waitlist on the way. Invite-only is a switch."""
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from lore.auth import accounts, ratelimit, signin
from lore.auth.settings import AuthSettings
from lore.auth.signin import client_ip
from lore.auth.tokens import hash_token
from lore.central.models import Invite, RateHit, User, Waitlist
from lore.config import LoreConfig
from tests.auth_fixtures import (
    BASE_URL, CSRF_SECRET, NOW, SESSION_SECRET, Clock, FakeMailer, FakeProvider,
    make_app, make_settings, open_magic_link,
)
from tests.central_fixtures import central_sessions

ENV = {"LORE_SESSION_SECRET": SESSION_SECRET, "LORE_CSRF_SECRET": CSRF_SECRET,
       "LORE_BASE_URL": "https://lore.example.org"}


def test_open_unless_the_switch_says_otherwise():
    assert AuthSettings.from_env(ENV).invite_only is False
    assert AuthSettings.from_env({**ENV, "LORE_INVITE_ONLY": "1"}).invite_only is True


def test_a_self_hosted_server_still_takes_only_the_people_its_admin_adds():
    assert AuthSettings.from_env({**ENV, "LORE_SELFHOST": "1"}).invite_only is True


@pytest.fixture
def env(tmp_path):
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    mailer = FakeMailer()
    app = make_app(LoreConfig(data_dir=tmp_path / "root"), sessions, mailer=mailer,
                   providers={n: FakeProvider(n) for n in ("google", "github")})
    return TestClient(app, base_url=BASE_URL, follow_redirects=False), sessions, mailer


def by_provider(client, name, invite=None):
    query = f"?invite={invite}" if invite else ""
    start = client.get(f"/auth/{name}/start{query}")
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    return client.get(f"/auth/{name}/callback", params={"code": "c", "state": state})


def by_email(client, mailer, invite=None):
    body = {"email": "reader@example.org", **({"invite": invite} if invite else {})}
    assert client.post("/auth/email", json=body).status_code == 202
    link = mailer.links()[-1]
    return open_magic_link(client, link[len(BASE_URL):])


@pytest.mark.parametrize("path", ["google", "github", "email"])
def test_a_new_person_gets_an_account_and_lands_in_the_app(env, path):
    client, sessions, mailer = env
    r = by_email(client, mailer) if path == "email" else by_provider(client, path)
    assert r.headers["location"] == "/app"
    assert client.get("/api/me").json()["user"]["email"] == "reader@example.org"
    with sessions() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(User)) == 2


@pytest.mark.parametrize("path", ["google", "email"])
def test_an_old_invite_link_just_signs_the_person_in(env, path):
    client, sessions, mailer = env
    with sessions() as db:
        code = accounts.create_invite(db, "alice", NOW)
        db.commit()
    r = (by_email(client, mailer, code) if path == "email"
         else by_provider(client, path, code))
    assert r.headers["location"] == "/app"
    with sessions() as db:
        assert db.get(Invite, hash_token(code)).used_by is None  # nothing needed it


def test_there_is_no_waitlist_page(env):
    r = env[0].get("/waitlist")
    assert r.status_code == 303 and r.headers["location"] == "/signin"


def test_the_sign_in_email_reads_for_a_new_person_too(env):
    client, _, mailer = env
    client.post("/auth/email", json={"email": "reader@example.org"})
    (mail,) = mailer.sent
    assert "creates your account" in mail["text"] and "creates your account" in mail["html"]


class _Request:
    def __init__(self, host, forwarded=""):
        self.headers = {"x-forwarded-for": forwarded} if forwarded else {}
        self.client = type("Client", (), {"host": host})()


def test_rate_limits_count_an_ipv6_network_not_each_of_its_addresses():
    ip = lambda host: client_ip(_Request(host), False)  # noqa: E731
    assert ip("2001:db8:1:2::1") == ip("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert ip("2001:db8:1:3::1") != ip("2001:db8:1:2::1")
    assert ip("203.0.113.7") == ip("::ffff:203.0.113.7") == "203.0.113.7"
    assert ip("testclient") == "testclient"
    assert client_ip(_Request("10.0.0.1", "1.2.3.4, 2001:db8::5"), True) == "2001:db8::/64"


def ask(client, email):
    return client.post("/auth/email", json={"email": email})


def test_the_waitlist_takes_nothing_while_sign_up_is_open(env):
    client, sessions, _ = env
    r = client.post("/api/waitlist", json={"email": "reader@example.org", "consent": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "signup_open"
    with sessions() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Waitlist)) == 0


@pytest.mark.parametrize("invite_only", [False, True])
def test_a_refused_send_is_said_the_same_to_every_address(tmp_path, invite_only):
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    mailer = FakeMailer()
    app = make_app(LoreConfig(data_dir=tmp_path / "root"), sessions, mailer=mailer,
                   auth=make_settings(invite_only=invite_only))
    client = TestClient(app, base_url=BASE_URL, follow_redirects=False)
    mailer.fail = True
    known, unknown = ask(client, "alice@example.org"), ask(client, "nobody@example.org")
    assert known.status_code == 503 and known.json()["error"]["code"] == "mail_failed"
    said = lambda r: (r.status_code, {**r.json()["error"], "request_id": None})  # noqa: E731
    assert said(unknown) == said(known)
    mailer.fail = False  # one send that works and every address hears so again
    assert ask(client, "alice@example.org").status_code == 202
    assert ask(client, "nobody@example.org").status_code == 202


def test_the_answer_is_not_given_before_the_floor(env, monkeypatch):
    slept = []
    monkeypatch.setattr(signin, "MIN_ANSWER_SECONDS", 30)
    monkeypatch.setattr(signin.time, "sleep", slept.append)
    ask(env[0], "reader@example.org")
    assert 29 < slept[0] <= 30


@pytest.mark.parametrize("same, per_hour, per_day", [
    ("email", signin.EMAIL_PER_HOUR, signin.EMAIL_PER_DAY),
    ("ip", signin.IP_PER_HOUR, signin.IP_PER_DAY),
])
def test_link_emails_are_limited_by_the_day_too(tmp_path, same, per_hour, per_day):
    sessions, _ = central_sessions(tmp_path, users=())
    clock = Clock()
    app = make_app(LoreConfig(data_dir=tmp_path / "root"), sessions, mailer=FakeMailer(),
                   auth_clock=clock, auth=make_settings(trust_proxy=True))
    client = TestClient(app, base_url=BASE_URL, follow_redirects=False)

    def one(n):
        address = "a@example.org" if same == "email" else f"p{n}@example.org"
        ip = "203.0.113.1" if same == "ip" else f"203.0.{n // 200}.{n % 200}"
        return client.post("/auth/email", json={"email": address},
                           headers={"X-Forwarded-For": ip})

    for n in range(per_day):
        if n and n % per_hour == 0:
            clock.now += timedelta(hours=1, seconds=1)
        assert one(n).status_code == 202
    clock.now += timedelta(hours=1, seconds=1)
    refused = one(per_day)
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "rate_limited"
    clock.now += timedelta(days=1)
    assert one(per_day + 1).status_code == 202


def test_hits_older_than_the_longest_window_are_deleted_on_write(tmp_path):
    sessions, _ = central_sessions(tmp_path, users=())
    with sessions() as db:
        ratelimit.allow(db, "k", "old", 5, NOW - ratelimit.LONGEST_WINDOW)
        ratelimit.allow(db, "k", "recent", 5, NOW - timedelta(hours=23))
        ratelimit.allow(db, "k", "new", 5, NOW)
        db.commit()
        assert db.scalar(sa.select(sa.func.count()).select_from(RateHit)) == 2

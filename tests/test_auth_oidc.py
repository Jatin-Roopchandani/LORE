"""Sign-in with a generic OpenID Connect provider: its settings, the provider
on a mock transport, the group limit and accounts made at the first sign-in.
No network."""
import logging
from urllib.parse import parse_qs, urlparse

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from lore.auth.providers import _httpx as httpx
from lore.auth.providers import OIDCProvider, Profile, ProviderError, default_providers
from lore.auth.settings import AuthConfigError, AuthSettings, OIDCClient
from lore.central.models import AuthSession, Identity, User
from lore.config import LoreConfig
from tests.auth_fixtures import (
    BASE_URL, CSRF_SECRET, SESSION_SECRET, FakeProvider, make_app, make_settings,
)
from tests.central_fixtures import central_sessions

ISSUER = "https://id.example.org"
CONFIG = OIDCClient(issuer=ISSUER, client_id="cid", client_secret="csecret")
DISCOVERY = {
    "issuer": ISSUER,
    "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post"],
    "authorization_endpoint": f"{ISSUER}/authorize",
    "token_endpoint": f"{ISSUER}/api/oidc/token",
    "userinfo_endpoint": f"{ISSUER}/api/oidc/userinfo",
}
TOKEN = {"access_token": "at", "token_type": "Bearer"}
USERINFO = {"sub": "u-1", "email": "Reader@Example.org", "email_verified": True,
            "name": "Reader", "groups": ["family", "readers"]}


def transport(seen, *, discovery=DISCOVERY, userinfo=USERINFO, discovery_status=200):
    def handler(request):
        seen.append(request)
        url = str(request.url)
        if url == f"{ISSUER}/.well-known/openid-configuration":
            return httpx.Response(discovery_status, json=discovery)
        if request.method == "POST" and url == DISCOVERY["token_endpoint"]:
            return httpx.Response(200, json=TOKEN)
        if request.method == "GET" and url == DISCOVERY["userinfo_endpoint"]:
            return httpx.Response(200, json=userinfo)
        return httpx.Response(404, json={})
    return httpx.MockTransport(handler)


def provider(seen=None, config=CONFIG, **kwargs):
    return OIDCProvider(config, transport=transport([] if seen is None else seen, **kwargs))


def fetch(prov):
    return prov.fetch_profile(code="the-code", code_verifier="v" * 64,
                              redirect_uri="https://lore.example.org/auth/oidc/callback")


# --- settings ---

def env(**extra):
    return {"LORE_SESSION_SECRET": SESSION_SECRET, "LORE_CSRF_SECRET": CSRF_SECRET,
            "LORE_BASE_URL": "https://lore.example.org", **extra}


FULL = {"LORE_OIDC_ISSUER": ISSUER, "LORE_OIDC_CLIENT_ID": "cid",
        "LORE_OIDC_CLIENT_SECRET": "csecret"}


def test_oidc_is_off_by_default():
    assert AuthSettings.from_env(env()).oidc is None
    assert "oidc" not in default_providers(None, None, None)


@pytest.mark.parametrize("missing", sorted(FULL))
def test_oidc_needs_the_issuer_the_client_id_and_the_secret(missing):
    partial = {k: v for k, v in FULL.items() if k != missing}
    assert AuthSettings.from_env(env(**partial)).oidc is None


def test_oidc_settings_and_their_defaults():
    oidc = AuthSettings.from_env(env(**FULL)).oidc
    assert oidc == OIDCClient(issuer=ISSUER, client_id="cid", client_secret="csecret")
    assert oidc.name == "Single sign-on" and oidc.scopes == "openid email profile"
    assert oidc.auto_create is False and oidc.allowed_groups == frozenset()
    assert oidc.groups_claim == "groups"
    assert list(default_providers(None, None, oidc)) == ["oidc"]


def test_oidc_settings_from_the_environment():
    oidc = AuthSettings.from_env(env(
        **FULL, LORE_OIDC_NAME="Pocket ID", LORE_OIDC_SCOPES="openid  email profile groups",
        LORE_OIDC_AUTO_CREATE="1", LORE_OIDC_ALLOWED_GROUPS=" family, friends ,,",
        LORE_OIDC_GROUPS_CLAIM="roles")).oidc
    assert oidc.name == "Pocket ID" and oidc.scopes == "openid email profile groups"
    assert oidc.auto_create is True and oidc.allowed_groups == {"family", "friends"}
    assert oidc.groups_claim == "roles"


def test_the_client_secret_is_not_in_a_repr():
    assert "csecret" not in repr(CONFIG) and "csecret" not in repr(provider())


@pytest.mark.parametrize("issuer", ["http://id.example.org", "id.example.org",
                                    "ftp://id.example.org", "https://"])
def test_an_issuer_that_is_not_https_is_refused_at_start(issuer):
    with pytest.raises(AuthConfigError):
        AuthSettings.from_env(env(**{**FULL, "LORE_OIDC_ISSUER": issuer}))


@pytest.mark.parametrize("issuer", ["http://localhost:1411", "http://127.0.0.1:1411",
                                    "http://[::1]:1411"])
def test_a_plain_http_issuer_is_accepted_on_this_computer_only(issuer):
    assert AuthSettings.from_env(env(**{**FULL, "LORE_OIDC_ISSUER": issuer})).oidc.issuer == issuer


# --- the provider, on a mock transport ---

def test_the_authorize_url_comes_from_discovery_with_state_and_pkce():
    seen = []
    url = provider(seen).authorize_url(
        redirect_uri="https://lore.example.org/auth/oidc/callback", state="st",
        code_verifier="v" * 64)
    q = parse_qs(urlparse(url).query)
    assert url.startswith(f"{ISSUER}/authorize?")
    assert q["state"] == ["st"] and q["code_challenge_method"] == ["S256"]
    assert q["code_challenge"][0] and q["code_challenge"][0] != "v" * 64
    assert q["scope"] == ["openid email profile"] and q["response_type"] == ["code"]
    assert q["client_id"] == ["cid"] and "csecret" not in url
    assert [str(r.url) for r in seen] == [f"{ISSUER}/.well-known/openid-configuration"]


def test_the_configured_scopes_are_asked_for():
    config = OIDCClient(issuer=ISSUER, client_id="cid", client_secret="csecret",
                        scopes="openid email profile groups")
    url = provider(config=config).authorize_url(redirect_uri="https://x/cb", state="st",
                                                code_verifier="v" * 64)
    assert parse_qs(urlparse(url).query)["scope"] == ["openid email profile groups"]


def test_a_trailing_slash_on_the_issuer_does_not_matter():
    config = OIDCClient(issuer=ISSUER + "/", client_id="cid", client_secret="csecret")
    assert fetch(provider(config=config)).subject == "u-1"
    assert fetch(provider(discovery={**DISCOVERY, "issuer": ISSUER + "/"})).subject == "u-1"


def test_the_profile_and_the_code_verifier_reach_the_token_endpoint():
    seen = []
    profile = fetch(provider(seen))
    assert profile == Profile("u-1", "Reader@Example.org", True, "Reader",
                              frozenset({"family", "readers"}))
    token, userinfo = seen[1], seen[2]
    form = parse_qs(token.content.decode())
    assert form["code"] == ["the-code"] and form["code_verifier"] == ["v" * 64]
    assert form["grant_type"] == ["authorization_code"]
    assert form["client_id"] == ["cid"] and form["client_secret"] == ["csecret"]
    assert userinfo.headers["authorization"] == "Bearer at"


def test_discovery_is_read_once():
    seen = []
    prov = provider(seen)
    prov.authorize_url(redirect_uri="https://x/cb", state="st", code_verifier="v" * 64)
    fetch(prov)
    fetch(prov)
    assert sum(str(r.url).endswith("/openid-configuration") for r in seen) == 1


def test_a_failed_discovery_is_not_kept(monkeypatch):
    monkeypatch.setattr(OIDCProvider, "RETRY_AFTER", 0.0)
    seen, answers = [], [503, 200]

    def handler(request):
        seen.append(request)
        return httpx.Response(answers.pop(0), json=DISCOVERY)
    prov = OIDCProvider(CONFIG, transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError):
        prov.authorize_url(redirect_uri="https://x/cb", state="st", code_verifier="v" * 64)
    assert prov.authorize_url(redirect_uri="https://x/cb", state="st",
                              code_verifier="v" * 64).startswith(f"{ISSUER}/authorize?")


@pytest.mark.parametrize("discovery", [
    {**DISCOVERY, "issuer": "https://evil.example.org"},          # another issuer's document
    {**DISCOVERY, "token_endpoint": "http://id.example.org/token"},  # a plain-http endpoint
    {k: v for k, v in DISCOVERY.items() if k != "userinfo_endpoint"},
    {k: v for k, v in DISCOVERY.items() if k != "issuer"},
    ["not", "an", "object"],
])
def test_an_unusable_discovery_document_is_refused(discovery):
    seen = []
    with pytest.raises(ProviderError):
        fetch(provider(seen, discovery=discovery))
    assert len(seen) == 1  # nothing was sent to an endpoint from that document


@pytest.mark.parametrize("methods", [["client_secret_basic"], None])
def test_the_secret_goes_in_the_header_unless_the_provider_takes_it_in_the_form(methods):
    seen = []
    discovery = {k: v for k, v in DISCOVERY.items()
                 if k != "token_endpoint_auth_methods_supported"}
    if methods is not None:
        discovery["token_endpoint_auth_methods_supported"] = methods
    fetch(provider(seen, discovery=discovery))
    token = seen[1]
    assert token.headers["authorization"].startswith("Basic ")
    assert "client_secret" not in parse_qs(token.content.decode())


@pytest.mark.parametrize("userinfo", [["a", "list"], "a string", 7, None])
def test_a_userinfo_answer_that_is_not_an_object_is_a_clean_failure(userinfo):
    with pytest.raises(ProviderError):
        fetch(provider(userinfo=userinfo))


def test_a_provider_that_is_down_is_not_asked_again_at_once(monkeypatch):
    seen, clock = [], [1000.0]

    def handler(request):
        seen.append(request)
        return httpx.Response(503, json={})
    monkeypatch.setattr("lore.auth.providers.time.monotonic", lambda: clock[0])
    prov = OIDCProvider(CONFIG, transport=httpx.MockTransport(handler))
    for _ in range(3):
        with pytest.raises(ProviderError):
            prov.authorize_url(redirect_uri="https://x/cb", state="st", code_verifier="v" * 64)
    assert len(seen) == 1
    clock[0] += OIDCProvider.RETRY_AFTER + 1
    with pytest.raises(ProviderError):
        prov.authorize_url(redirect_uri="https://x/cb", state="st", code_verifier="v" * 64)
    assert len(seen) == 2


@pytest.mark.parametrize("flag,expected", [(False, False), ("false", False),
                                           (None, False), ("true", True), (True, True)])
def test_email_verified_must_be_true(flag, expected):
    info = {k: v for k, v in USERINFO.items() if k != "email_verified"}
    if flag is not None:
        info["email_verified"] = flag
    assert fetch(provider(userinfo=info)).email_verified is expected


@pytest.mark.parametrize("claim,expected", [
    (["a", "b"], frozenset({"a", "b"})), ("solo", frozenset({"solo"})),
    ([], frozenset()), (["a", 7, None], frozenset({"a"})), (None, None), ({"a": 1}, None),
])
def test_the_groups_claim_is_a_list_or_one_name(claim, expected):
    info = {k: v for k, v in USERINFO.items() if k != "groups"}
    if claim is not None:
        info["groups"] = claim
    assert fetch(provider(userinfo=info)).groups == expected


def test_the_groups_claim_has_a_configurable_name():
    config = OIDCClient(issuer=ISSUER, client_id="cid", client_secret="csecret",
                        groups_claim="roles")
    profile = fetch(provider(config=config, userinfo={**USERINFO, "roles": ["admins"]}))
    assert profile.groups == {"admins"}


def test_the_name_falls_back_to_the_preferred_username():
    info = {**USERINFO, "name": None, "preferred_username": "reader"}
    assert fetch(provider(userinfo=info)).name == "reader"


def test_a_missing_subject_is_a_clean_failure():
    info = {k: v for k, v in USERINFO.items() if k != "sub"}
    with pytest.raises(ProviderError):
        fetch(provider(userinfo=info))


def test_a_provider_error_never_quotes_the_response():
    def handler(request):
        if str(request.url).endswith("/openid-configuration"):
            return httpx.Response(200, json=DISCOVERY)
        return httpx.Response(400, json={"error": "invalid_grant", "leak": "sekrit-token"})
    prov = OIDCProvider(CONFIG, transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as err:
        fetch(prov)
    assert "sekrit" not in str(err.value) and "csecret" not in str(err.value)
    assert err.value.__cause__ is None


# --- the routes: the group limit and accounts at the first sign-in ---

def make_env(tmp_path, *, selfhost=False, users=("alice",), **oidc):
    root = LoreConfig(data_dir=tmp_path / "root")
    sessions, _ = central_sessions(tmp_path, users=users + (("root",) if selfhost else ()))
    if selfhost:  # a set-up server: the first-run gate is closed once an admin exists
        with sessions() as db:
            db.get(User, "root").role = "admin"
            db.commit()
    fake, google = FakeProvider("oidc"), FakeProvider("google")
    settings = make_settings(selfhost=selfhost, oidc=OIDCClient(
        issuer=ISSUER, client_id="cid", client_secret="csecret", **oidc))
    extra = {"selfhost": True} if selfhost else {}
    app = make_app(root, sessions, providers={"oidc": fake, "google": google},
                   auth=settings, **extra)
    client = TestClient(app, base_url=BASE_URL, follow_redirects=False)
    return client, sessions, fake, google


def run(client, provider="oidc"):
    r = client.get(f"/auth/{provider}/start")
    assert r.status_code == 303
    state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
    return client.get(f"/auth/{provider}/callback", params={"code": "c", "state": state})


def users(sessions):
    with sessions() as db:
        return {u.email: u for u in db.scalars(sa.select(User))}


def count(sessions, model):
    with sessions() as db:
        return db.scalar(sa.select(sa.func.count()).select_from(model))


def test_the_sign_in_page_gets_the_button_text(tmp_path):
    client, *_ = make_env(tmp_path, name="Pocket ID")
    body = client.get("/auth/providers").json()
    assert body["providers"] == ["google", "oidc"] and body["oidc_name"] == "Pocket ID"


def test_no_button_text_without_the_provider(tmp_path):
    root = LoreConfig(data_dir=tmp_path / "root")
    sessions, _ = central_sessions(tmp_path, users=())
    app = make_app(root, sessions, providers={"google": FakeProvider()})
    assert "oidc_name" not in TestClient(app, base_url=BASE_URL).get("/auth/providers").json()


def test_a_new_person_still_needs_an_invite_by_default(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path)
    fake.profile = Profile("s-new", "new@example.org", True, "New")
    assert run(client).headers["location"] == "/waitlist"
    assert "new@example.org" not in users(sessions) and count(sessions, AuthSession) == 0


def test_auto_create_makes_the_account_at_the_first_sign_in(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, auto_create=True)
    fake.profile = Profile("s-new", "new@example.org", True, "New")
    assert run(client).headers["location"] == "/app"
    user = users(sessions)["new@example.org"]
    assert user.role == "user" and user.status == "active" and user.name == "New"
    assert count(sessions, AuthSession) == 1
    # The second sign-in is the same account, by the provider's subject.
    fake.profile = Profile("s-new", "renamed@example.org", True, "New")
    assert run(client).headers["location"] == "/app"
    assert "renamed@example.org" not in users(sessions) and count(sessions, Identity) == 1


def test_auto_create_links_an_existing_account_by_its_verified_email(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, auto_create=True)
    before = users(sessions)
    (email, alice), = before.items()
    fake.profile = Profile("s-alice", email, True, "Alice")
    assert run(client).headers["location"] == "/app"
    assert set(users(sessions)) == {email}
    with sessions() as db:
        identity = db.scalars(sa.select(Identity)).one()
    assert (identity.provider, identity.provider_user_id, identity.user_id) == (
        "oidc", "s-alice", alice.id)


def test_a_second_person_at_the_provider_with_the_same_email_is_refused(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, auto_create=True)
    (email, alice), = users(sessions).items()
    fake.profile = Profile("s-alice", email, True, "Alice")
    assert run(client).headers["location"] == "/app"
    # Somebody else there was given (or gave themselves) alice's address.
    fake.profile = Profile("s-mallory", email, True, "Mallory")
    assert run(client).headers["location"] == "/signin?error=identity_conflict"
    with sessions() as db:
        linked = [(i.provider_user_id, i.user_id) for i in db.scalars(sa.select(Identity))]
    assert linked == [("s-alice", alice.id)] and count(sessions, AuthSession) == 1
    # alice herself still signs in.
    fake.profile = Profile("s-alice", email, True, "Alice")
    assert run(client).headers["location"] == "/app"


def test_the_same_email_at_another_provider_is_still_one_account(tmp_path):
    client, sessions, fake, google = make_env(tmp_path)
    (email, alice), = users(sessions).items()
    fake.profile = Profile("s-alice", email, True, "Alice")
    google.profile = Profile("g-alice", email, True, "Alice")
    assert run(client).headers["location"] == "/app"
    assert run(client, "google").headers["location"] == "/app"
    assert count(sessions, Identity) == 2 and set(users(sessions)) == {email}


def test_the_real_provider_being_down_fails_start_and_callback_cleanly(tmp_path):
    root = LoreConfig(data_dir=tmp_path / "root")
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    real = OIDCProvider(CONFIG, transport=httpx.MockTransport(
        lambda request: httpx.Response(503, json={})))
    app = make_app(root, sessions, providers={"oidc": real},
                   auth=make_settings(oidc=CONFIG))
    client = TestClient(app, base_url=BASE_URL, follow_redirects=False)
    r = client.get("/auth/oidc/start")
    assert r.status_code == 303 and r.headers["location"] == "/signin?error=oauth_failed"
    assert count(sessions, AuthSession) == 0


def test_auto_create_is_for_oidc_only(tmp_path):
    client, sessions, _, google = make_env(tmp_path, auto_create=True)
    google.profile = Profile("g-new", "new@example.org", True, "New")
    assert run(client, "google").headers["location"] == "/waitlist"
    assert "new@example.org" not in users(sessions)


def test_auto_create_still_needs_a_verified_email(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, auto_create=True)
    fake.profile = Profile("s-new", "new@example.org", False, "New")
    assert run(client).headers["location"] == "/signin?error=email_unverified"
    assert "new@example.org" not in users(sessions)


def test_a_disabled_account_stays_out_with_auto_create(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, auto_create=True)
    (email, alice), = users(sessions).items()
    with sessions() as db:
        db.get(User, alice.id).status = "disabled"
        db.commit()
    fake.profile = Profile("s-alice", email, True, "Alice")
    assert run(client).headers["location"] == "/signin?error=account_disabled"
    assert count(sessions, AuthSession) == 0


@pytest.mark.parametrize("groups,allowed", [
    (frozenset({"family"}), True), (frozenset({"guests", "friends"}), True),
    (frozenset({"strangers"}), False), (frozenset(), False), (None, False),
])
def test_the_group_limit(tmp_path, groups, allowed):
    client, sessions, fake, _ = make_env(
        tmp_path, auto_create=True, allowed_groups=frozenset({"family", "friends"}))
    fake.profile = Profile("s-new", "new@example.org", True, "New", groups)
    where = run(client).headers["location"]
    assert where == ("/app" if allowed else "/signin?error=not_allowed")
    assert ("new@example.org" in users(sessions)) is allowed
    assert count(sessions, AuthSession) == (1 if allowed else 0)


def test_the_group_limit_is_checked_at_every_sign_in(tmp_path):
    client, sessions, fake, _ = make_env(
        tmp_path, auto_create=True, allowed_groups=frozenset({"family"}))
    fake.profile = Profile("s-new", "new@example.org", True, "New", frozenset({"family"}))
    assert run(client).headers["location"] == "/app"
    # Taken out of the group at the provider: the account stays, a new session does not start.
    fake.profile = Profile("s-new", "new@example.org", True, "New", frozenset({"other"}))
    assert run(client).headers["location"] == "/signin?error=not_allowed"
    assert count(sessions, AuthSession) == 1


def test_the_group_limit_does_not_touch_the_other_providers(tmp_path):
    client, sessions, _, google = make_env(tmp_path, allowed_groups=frozenset({"family"}))
    (email, _), = users(sessions).items()
    google.profile = Profile("g-alice", email, True, "Alice")
    assert run(client, "google").headers["location"] == "/app"


def test_no_group_limit_means_groups_are_not_needed(tmp_path):
    client, _, fake, _ = make_env(tmp_path, auto_create=True)
    fake.profile = Profile("s-new", "new@example.org", True, "New", None)
    assert run(client).headers["location"] == "/app"


def test_a_refusal_logs_no_email_or_group(tmp_path, caplog):
    client, _, fake, _ = make_env(tmp_path, allowed_groups=frozenset({"family"}))
    fake.profile = Profile("s-new", "new@example.org", True, "New", frozenset({"strangers"}))
    with caplog.at_level(logging.INFO, logger="lore.auth"):
        run(client)
    assert "new@example.org" not in caplog.text and "strangers" not in caplog.text


def test_a_provider_that_cannot_be_reached_fails_the_start_cleanly(tmp_path):
    client, _, fake, _ = make_env(tmp_path)

    def down(**_):
        raise ProviderError("oidc discovery failed (ConnectError)")
    fake.authorize_url = down
    r = client.get("/auth/oidc/start")
    assert r.status_code == 303 and r.headers["location"] == "/signin?error=oauth_failed"


# --- self-host mode ---

def test_self_host_offers_oidc_next_to_the_password(tmp_path):
    client, *_ = make_env(tmp_path, selfhost=True, name="Pocket ID")
    body = client.get("/auth/providers").json()
    assert body["providers"] == ["google", "oidc"] and body["password"] is True
    assert body["oidc_name"] == "Pocket ID" and body["selfhost"] is True


def test_self_host_a_new_person_without_auto_create_is_told_to_ask_the_admin(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, selfhost=True)
    fake.profile = Profile("s-new", "new@example.org", True, "New")
    # No waitlist on a self-hosted server: back to the sign-in page, with a reason.
    assert run(client).headers["location"] == "/signin?error=no_account"
    assert "new@example.org" not in users(sessions)


def test_self_host_auto_create_makes_the_account(tmp_path):
    client, sessions, fake, _ = make_env(tmp_path, selfhost=True, auto_create=True,
                                         allowed_groups=frozenset({"family"}))
    fake.profile = Profile("s-new", "new@example.org", True, "New", frozenset({"family"}))
    assert run(client).headers["location"] == "/app"
    assert users(sessions)["new@example.org"].role == "user"


def test_self_host_oidc_cannot_be_used_before_the_first_admin_exists(tmp_path):
    root = LoreConfig(data_dir=tmp_path / "root")
    sessions, _ = central_sessions(tmp_path, users=())
    fake = FakeProvider("oidc")
    app = make_app(root, sessions, selfhost=True, providers={"oidc": fake},
                   auth=make_settings(selfhost=True, oidc=OIDCClient(
                       issuer=ISSUER, client_id="cid", client_secret="csecret",
                       auto_create=True)))
    client = TestClient(app, base_url=BASE_URL, follow_redirects=False)
    assert client.get("/auth/oidc/start").status_code == 409
    assert fake.authorized == [] and users(sessions) == {}


# --- the database (migration 0018) ---

def test_an_identity_may_be_oidc_and_nothing_else_new(tmp_path):
    from sqlalchemy.exc import IntegrityError
    from tests.auth_fixtures import NOW
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    with sessions() as db:
        db.add(Identity(provider="oidc", provider_user_id="s-1", user_id="alice",
                        created_at=NOW))
        db.commit()
        db.add(Identity(provider="myspace", provider_user_id="s-2", user_id="alice",
                        created_at=NOW))
        with pytest.raises(IntegrityError):
            db.commit()


def test_going_back_a_migration_removes_only_the_oidc_identities(tmp_path):
    from alembic import command
    from lore.central import migrate
    from tests.auth_fixtures import NOW
    sessions, url = central_sessions(tmp_path, users=("alice",))
    with sessions() as db:
        for name in ("oidc", "google"):
            db.add(Identity(provider=name, provider_user_id="s-1", user_id="alice",
                            created_at=NOW))
        db.commit()
    command.downgrade(migrate.alembic_config(url), "0017")
    with sessions() as db:
        assert [i.provider for i in db.scalars(sa.select(Identity))] == ["google"]
        assert db.get(User, "alice") is not None
    migrate.upgrade(url)
    with sessions() as db:
        db.add(Identity(provider="oidc", provider_user_id="s-1", user_id="alice",
                        created_at=NOW))
        db.commit()

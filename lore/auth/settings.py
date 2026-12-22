"""Auth configuration, read once from the environment (never from a request).

Secrets are required in multi mode and the app refuses to start without them:
a server that signs cookies with a default key is worse than one that is down.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

ENV_SESSION_SECRET = "LORE_SESSION_SECRET"
ENV_CSRF_SECRET = "LORE_CSRF_SECRET"
ENV_BASE_URL = "LORE_BASE_URL"
ENV_COOKIE_SECURE = "LORE_COOKIE_SECURE"
ENV_INVITE_ONLY = "LORE_INVITE_ONLY"
ENV_TRUST_PROXY = "LORE_TRUST_PROXY"
ENV_RESEND_KEY = "LORE_RESEND_API_KEY"
ENV_MAIL_FROM = "LORE_MAIL_FROM"
ENV_MAIL_REPLY_TO = "LORE_MAIL_REPLY_TO"  # optional: where replies to LORE mail go
ENV_NOTIFY_EMAIL = "LORE_NOTIFY_EMAIL"  # optional: who hears of each new invite request
# A generic OpenID Connect provider; on when issuer, client id and secret are set.
ENV_OIDC_ISSUER = "LORE_OIDC_ISSUER"
ENV_OIDC_NAME = "LORE_OIDC_NAME"
ENV_OIDC_SCOPES = "LORE_OIDC_SCOPES"
ENV_OIDC_AUTO_CREATE = "LORE_OIDC_AUTO_CREATE"
ENV_OIDC_ALLOWED_GROUPS = "LORE_OIDC_ALLOWED_GROUPS"
ENV_OIDC_GROUPS_CLAIM = "LORE_OIDC_GROUPS_CLAIM"
MIN_SECRET_CHARS = 32


class AuthConfigError(RuntimeError):
    """The multi-user auth configuration is missing or unsafe."""


@dataclass(frozen=True)
class OAuthClient:
    client_id: str
    client_secret: str = field(repr=False)  # never in a log line or a repr


# Hosts a plain-http issuer is accepted for: development on this computer only.
_LOOPBACK = ("localhost", "127.0.0.1", "::1")


def secure_url(url: object) -> bool:
    """An https:// address, or plain http:// on this computer (development)."""
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    if not host:
        return False
    return parts.scheme == "https" or (parts.scheme == "http" and host in _LOOPBACK)


@dataclass(frozen=True)
class OIDCClient:
    """A generic OpenID Connect provider (Authentik, Keycloak, Pocket ID, ...):
    its endpoints come from the issuer's discovery document."""

    issuer: str
    client_id: str
    client_secret: str = field(repr=False)  # never in a log line or a repr
    # The text on the sign-in button.
    name: str = "Single sign-on"
    scopes: str = "openid email profile"
    # A first sign-in makes the account, with no invite. Off: a new person
    # needs an invite, or an account with that email, like everyone else.
    auto_create: bool = False
    # When not empty, only a member of one of these groups signs in through
    # this provider (checked at every sign-in, not only the first).
    allowed_groups: frozenset[str] = frozenset()
    groups_claim: str = "groups"

    def __post_init__(self) -> None:
        if not secure_url(self.issuer):
            raise AuthConfigError(
                f"{ENV_OIDC_ISSUER} must be an https:// address"
                " (http:// only on localhost)")


@dataclass(frozen=True)
class AuthSettings:
    # Signs the OAuth flow cookie and the magic-link token.
    session_secret: str = field(repr=False)
    # Keys the per-session CSRF token (HMAC of the session cookie).
    csrf_secret: str = field(repr=False)
    # The public origin, e.g. https://lore.jrvn.site. Redirect URIs and mailed
    # links are built from this, never from the request's Host header.
    base_url: str = "http://127.0.0.1:8766"
    cookie_secure: bool = True
    invite_only: bool = True
    # Behind Caddy: take the client address from X-Forwarded-For (last entry).
    trust_proxy: bool = False
    google: OAuthClient | None = None
    github: OAuthClient | None = None
    oidc: OIDCClient | None = None
    resend_api_key: str | None = field(default=None, repr=False)
    mail_from: str = "LORE <login@lore.jrvn.site>"
    mail_reply_to: str | None = None
    # Mailed a short note for each new waitlist request; None: no note.
    notify_email: str | None = None
    # Self-host mode (LORE_SELFHOST, lore.selfhost): password sign-in, the
    # first-run admin, the admin's provider for everyone, no public pages.
    selfhost: bool = False

    def __post_init__(self) -> None:
        for name, value in (("session", self.session_secret),
                            ("CSRF", self.csrf_secret)):
            if len(value) < MIN_SECRET_CHARS:
                raise AuthConfigError(
                    f"the {name} secret must be at least {MIN_SECRET_CHARS} characters")
        if self.session_secret == self.csrf_secret:
            raise AuthConfigError("the session and CSRF secrets must differ")
        if self.cookie_secure and not self.base_url.startswith("https://"):
            raise AuthConfigError(
                "LORE_BASE_URL must be https:// while secure cookies are on"
                f" (set {ENV_COOKIE_SECURE}=0 only for local http development)")

    @property
    def origin(self) -> str:
        return self.base_url.rstrip("/")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "AuthSettings":
        env = os.environ if environ is None else environ

        def flag(name: str, default: bool) -> bool:
            raw = env.get(name, "").strip().lower()
            if not raw:
                return default
            return raw in ("1", "true", "yes", "on")

        def client(prefix: str) -> OAuthClient | None:
            cid = env.get(f"LORE_{prefix}_CLIENT_ID", "").strip()
            secret = env.get(f"LORE_{prefix}_CLIENT_SECRET", "").strip()
            return OAuthClient(cid, secret) if cid and secret else None

        def oidc() -> OIDCClient | None:
            issuer = env.get(ENV_OIDC_ISSUER, "").strip()
            basic = client("OIDC")
            if not (issuer and basic):
                return None
            groups = frozenset(g.strip() for g in
                               env.get(ENV_OIDC_ALLOWED_GROUPS, "").split(",") if g.strip())
            return OIDCClient(
                issuer=issuer, client_id=basic.client_id,
                client_secret=basic.client_secret,
                name=env.get(ENV_OIDC_NAME, "").strip()[:60] or OIDCClient.name,
                scopes=" ".join(env.get(ENV_OIDC_SCOPES, "").split()) or OIDCClient.scopes,
                auto_create=flag(ENV_OIDC_AUTO_CREATE, False),
                allowed_groups=groups,
                groups_claim=env.get(ENV_OIDC_GROUPS_CLAIM, "").strip()
                or OIDCClient.groups_claim)

        from lore.selfhost import DEFAULT_BASE_URL, selfhost_enabled
        selfhost = selfhost_enabled(env)
        # Self-host: the address has a default (docker-compose.yml's port),
        # and cookies are Secure exactly when that address is https, so a
        # server on http://localhost or a LAN address can sign anyone in.
        # LORE_COOKIE_SECURE still overrides. The hosted site: both required.
        required = (ENV_SESSION_SECRET, ENV_CSRF_SECRET) + (() if selfhost else (ENV_BASE_URL,))
        missing = [n for n in required if not env.get(n, "").strip()]
        if missing:
            raise AuthConfigError("multi-user mode needs " + ", ".join(missing))
        base_url = env.get(ENV_BASE_URL, "").strip() or DEFAULT_BASE_URL
        return cls(
            session_secret=env[ENV_SESSION_SECRET].strip(),
            csrf_secret=env[ENV_CSRF_SECRET].strip(),
            base_url=base_url,
            cookie_secure=flag(ENV_COOKIE_SECURE,
                               base_url.startswith("https://") if selfhost else True),
            selfhost=selfhost,
            invite_only=flag(ENV_INVITE_ONLY, True),
            trust_proxy=flag(ENV_TRUST_PROXY, False),
            google=client("GOOGLE"), github=client("GITHUB"), oidc=oidc(),
            resend_api_key=env.get(ENV_RESEND_KEY, "").strip() or None,
            mail_from=env.get(ENV_MAIL_FROM, "").strip() or cls.mail_from,
            mail_reply_to=env.get(ENV_MAIL_REPLY_TO, "").strip() or None,
            notify_email=env.get(ENV_NOTIFY_EMAIL, "").strip() or None,
        )

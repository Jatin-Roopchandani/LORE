"""BookOrbit OPDS settings from the environment.

* LORE_OPDS_BASE_URL: the BookOrbit origin (https://books.example.com) or its
  OPDS endpoint (.../api/v1/opds). Empty: the feature is off.
* LORE_OPDS_USERNAME / LORE_OPDS_PASSWORD: optional HTTP Basic Auth for the
  OPDS account. Never logged.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

ENV_BASE = "LORE_OPDS_BASE_URL"
ENV_USER = "LORE_OPDS_USERNAME"
ENV_PASSWORD = "LORE_OPDS_PASSWORD"
DEFAULT_OPDS_PATH = "/api/v1/opds"


def origin_of(url: str) -> tuple[str, str, int]:
    parts = urlsplit(url)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return parts.scheme, (parts.hostname or "").lower(), port


def _plain_url(raw: str) -> str:
    url = (raw or "").strip()
    parts = urlsplit(url)
    if parts.scheme not in ("https", "http") or not parts.hostname:
        raise ValueError(f"{ENV_BASE} must be an http(s) address, not {raw!r}")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError(f"{ENV_BASE} must be a plain address (no login, query or #)")
    return url


def catalog_url(base: str) -> str:
    """The OPDS root: the given path, or /api/v1/opds on a bare origin."""
    parts = urlsplit(base)
    path = parts.path or ""
    if path in ("", "/"):
        path = DEFAULT_OPDS_PATH
    return urlunsplit((parts.scheme, parts.netloc, path.rstrip("/") or DEFAULT_OPDS_PATH,
                       "", ""))


@dataclass(frozen=True)
class OpdsSettings:
    enabled: bool = False
    base_url: str = ""
    catalog: str = ""
    username: str = ""
    password: str = ""

    @property
    def origin(self) -> tuple[str, str, int] | None:
        return origin_of(self.base_url) if self.base_url else None

    @property
    def https_only(self) -> bool:
        return bool(self.base_url) and urlsplit(self.base_url).scheme == "https"

    @classmethod
    def from_env(cls, env=None) -> "OpdsSettings":
        env = os.environ if env is None else env
        raw = (env.get(ENV_BASE) or "").strip()
        if not raw:
            return cls()
        base = _plain_url(raw)
        return cls(
            enabled=True,
            base_url=base,
            catalog=catalog_url(base),
            username=(env.get(ENV_USER) or "").strip(),
            password=env.get(ENV_PASSWORD) or "",
        )

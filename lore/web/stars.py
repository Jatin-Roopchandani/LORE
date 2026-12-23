"""The public repository's star count, for the hosted site's top bar.

Fetched from GitHub in a background thread and kept for some hours. Asking for
it never waits and never fails a page: until a fetch succeeds it is None, and
the page shows its own "300+" (web/src/pages/site/stars.ts).
"""
from __future__ import annotations

import logging
import threading
import time

import httpx

REPO_API = "https://api.github.com/repos/Jatin-Roopchandani/LORE"
USER_AGENT = "lore-web"
TIMEOUT_S = 5.0
FRESH_S = 6 * 3600
RETRY_S = 30 * 60  # after a failure: well within GitHub's anonymous limit

_log = logging.getLogger(__name__)


def fetch_stars() -> int | None:
    """The repository's star count now, or None when GitHub doesn't say."""
    try:
        r = httpx.get(REPO_API, timeout=TIMEOUT_S, headers={
            "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
        r.raise_for_status()
        count = r.json()["stargazers_count"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        _log.info("star count not fetched: %s", type(error).__name__)
        return None
    return count if type(count) is int and count >= 0 else None


class StarCount:
    """The last known count, refreshed behind the reader's back."""

    def __init__(self, fetch=None, clock=time.monotonic) -> None:
        self._fetch = fetch or fetch_stars
        self._clock = clock
        self._lock = threading.Lock()
        self._count: int | None = None
        self._due = 0.0
        self._busy = False
        self.thread: threading.Thread | None = None  # the running refresh (tests join it)

    def get(self) -> int | None:
        with self._lock:
            if not self._busy and self._clock() >= self._due:
                self._busy = True
                self.thread = threading.Thread(target=self._refresh, name="lore-stars",
                                               daemon=True)
                self.thread.start()
            return self._count

    def _refresh(self) -> None:
        count = None
        try:
            count = self._fetch()
        finally:
            with self._lock:
                if count is not None:  # a failure keeps the last good count
                    self._count = count
                self._due = self._clock() + (FRESH_S if count is not None else RETRY_S)
                self._busy = False

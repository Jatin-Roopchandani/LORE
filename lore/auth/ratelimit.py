"""A small rate limit on the central database: N hits per key per window.

A counter per key (email, IP) kept as rows in `rate_hits`, so it is shared by
every web process and survives a restart. Keys are hashed, so the table holds
no addresses. Over the limit, the request is refused and NOT recorded, so the
window slides rather than extending a lockout. No window is longer than
LONGEST_WINDOW, so older rows are deleted as new ones are written.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lore.central.models import RateHit

WINDOW = timedelta(hours=1)
DAY = timedelta(hours=24)
LONGEST_WINDOW = DAY


def _key(kind: str, who: str) -> str:
    return f"{kind}:{hashlib.sha256(who.encode()).hexdigest()[:48]}"


def record(db: Session, key: str, now: datetime, n: int = 1) -> None:
    """Write `n` hits, and drop every row too old for any limit to count."""
    db.execute(sa.delete(RateHit).where(RateHit.at <= now - LONGEST_WINDOW))
    db.add_all(RateHit(key=key, at=now) for _ in range(n))
    db.flush()


def count(db: Session, key: str, now: datetime, window: timedelta) -> int:
    return db.scalar(sa.select(sa.func.count()).select_from(RateHit).where(
        RateHit.key == key, RateHit.at > now - window))


def allow(db: Session, kind: str, who: str, limit: int, now: datetime,
          window: timedelta = WINDOW, *, daily: int | None = None) -> bool:
    """Record a hit and return True, or return False if `who` is at the limit
    for the window, or at the `daily` one."""
    key = _key(kind, who)
    if count(db, key, now, window) >= limit:
        return False
    if daily is not None and count(db, key, now, DAY) >= daily:
        return False
    record(db, key, now)
    return True

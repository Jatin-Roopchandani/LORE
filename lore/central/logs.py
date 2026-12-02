"""Application event and error logs (Settings -> Logs).

Stores structured log rows in the central `app_logs` table so both the web
process and `lore worker` write to one place, and Settings -> Logs can inspect
API results/errors, EPUB reading & book processing, login/auth events, and
system warnings/errors.

Safety:
- Every string in `message` and `detail` is scrubbed of API keys and query
  secrets (`lore.auth.redact`) and capped in size before hitting the database.
- Keys in `detail` whose names look secret (password, token, secret, cookie,
  authorization, api_key) are masked unconditionally.
- Writing a log row is best-effort (`record` never raises), so a database hiccup
  can never break an API call, upload, sign-in, or worker job.
- Rows are bounded by both age (`RETENTION`, 14 days) and total count
  (`MAX_ROWS`, 2000), trimmed cheaply on periodic writes.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session, sessionmaker

from lore import tracing
from lore.central.models import AppLog, utcnow

LEVELS = ("info", "warning", "error")
CATEGORIES = ("api", "epub", "auth", "system")

RETENTION = timedelta(days=14)
MAX_ROWS = 2000
MAX_MESSAGE_BYTES = 4096
MAX_DETAIL_BYTES = 16 * 1024
_PRUNE_EVERY = 50

_SECRET_KEYS = frozenset({
    "password", "current", "confirm", "new_password", "password_hash",
    "token", "access_token", "refresh_token", "id_token", "csrf",
    "secret", "client_secret", "api_key", "key", "authorization", "cookie",
})

_write_count = 0
_write_lock = threading.Lock()


def _is_secret_key(name: str) -> bool:
    low = name.lower()
    if low in _SECRET_KEYS:
        return True
    return any(part in low for part in ("password", "secret", "token", "api_key", "cookie"))


def _clean_detail(value: Any, depth: int = 0) -> Any:
    """Recursively redact secrets and cap depth/size for JSON storage."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if depth >= 5:
        return tracing.clean(str(value))
    if isinstance(value, str):
        return tracing.cap(tracing.clean(value), 2048)
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for i, (k, v) in enumerate(value.items()):
            if i >= 40:
                out["_truncated"] = True
                break
            key = str(k)[:80]
            if _is_secret_key(key):
                out[key] = "[redacted]"
            else:
                out[key] = _clean_detail(v, depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        items = [_clean_detail(v, depth + 1) for v in value[:30]]
        if len(value) > 30:
            items.append(f"… ({len(value) - 30} more)")
        return items
    return tracing.cap(tracing.clean(str(value)), 2048)


def _prepare_detail(detail: dict | None) -> dict | None:
    if not detail or not isinstance(detail, dict):
        return None
    cleaned = _clean_detail(detail)
    raw = json.dumps(cleaned, ensure_ascii=False, default=str).encode("utf-8")
    if len(raw) <= MAX_DETAIL_BYTES:
        return cleaned
    return {"truncated": True, "bytes": len(raw),
            "preview": tracing.cap(raw.decode("utf-8", errors="ignore"), 2048)}


def _normalize_level(level: str) -> str:
    low = (level or "info").lower()
    if low in ("warn", "warning"):
        return "warning"
    if low in ("err", "error", "critical", "fatal", "exception"):
        return "error"
    return "info"


def _normalize_category(category: str) -> str:
    low = (category or "system").lower()
    return low if low in CATEGORIES else "system"


def write_row(session: Session, *, level: str = "info", category: str = "system",
              source: str = "app", message: str, detail: dict | None = None,
              user_id: str | None = None, request_id: str | None = None,
              now: datetime | None = None) -> AppLog:
    """Insert one `AppLog` row into `session` (caller commits)."""
    clean_msg = tracing.cap(tracing.clean(message) or "", MAX_MESSAGE_BYTES) or ""
    rid = request_id if request_id is not None else tracing.current_request_id()
    row = AppLog(
        created_at=now or utcnow(),
        level=_normalize_level(level),
        category=_normalize_category(category),
        source=(source or "app")[:64],
        message=clean_msg,
        detail=_prepare_detail(detail),
        user_id=user_id[:64] if isinstance(user_id, str) and user_id else None,
        request_id=rid[:36] if isinstance(rid, str) and rid else None,
    )
    session.add(row)
    return row


def prune(session: Session, *, now: datetime | None = None,
          max_rows: int = MAX_ROWS) -> int:
    """Remove rows past RETENTION or beyond `max_rows` newest rows."""
    gone = 0
    cutoff = (now or utcnow()) - RETENTION
    res = session.execute(sa.delete(AppLog).where(AppLog.created_at < cutoff)
                          .execution_options(synchronize_session=False))
    gone += res.rowcount or 0
    if max_rows > 0:
        nth = session.scalar(
            sa.select(AppLog.id).order_by(AppLog.id.desc()).offset(max_rows).limit(1))
        if nth is not None:
            res2 = session.execute(sa.delete(AppLog).where(AppLog.id <= nth)
                                   .execution_options(synchronize_session=False))
            gone += res2.rowcount or 0
    return gone


def record(sessions: sessionmaker[Session] | None, *, level: str = "info",
           category: str = "system", source: str = "app", message: str,
           detail: dict | None = None, user_id: str | None = None,
           request_id: str | None = None, now: datetime | None = None) -> bool:
    """Best-effort log write on its own short transaction. Never raises."""
    if sessions is None:
        return False
    global _write_count
    do_prune = False
    with _write_lock:
        _write_count += 1
        if _write_count >= _PRUNE_EVERY:
            _write_count = 0
            do_prune = True
    try:
        with sessions() as db:
            write_row(db, level=level, category=category, source=source,
                      message=message, detail=detail, user_id=user_id,
                      request_id=request_id, now=now)
            if do_prune:
                prune(db, now=now)
            db.commit()
        return True
    except Exception:  # noqa: BLE001 -- logging must never fail the caller
        return False


def list_logs(session: Session, *, user_id: str | None = None,
              category: str | None = None, level: str | None = None,
              query: str | None = None, limit: int = 100,
              before_id: int | None = None) -> tuple[list[AppLog], bool]:
    """Newest-first page of logs matching the filters. Returns `(rows, has_more)`."""
    limit = max(1, min(int(limit), 500))
    stmt = sa.select(AppLog)
    if user_id is not None:
        stmt = stmt.where(AppLog.user_id == user_id)
    if category and category in CATEGORIES:
        stmt = stmt.where(AppLog.category == category)
    if level and level in LEVELS:
        stmt = stmt.where(AppLog.level == level)
    if before_id is not None:
        stmt = stmt.where(AppLog.id < before_id)
    if query:
        term = query.strip()
        if term:
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            stmt = stmt.where(sa.or_(
                AppLog.message.ilike(like, escape="\\"),
                AppLog.source.ilike(like, escape="\\"),
                AppLog.request_id.ilike(like, escape="\\"),
            ))
    stmt = stmt.order_by(AppLog.id.desc()).limit(limit + 1)
    rows = list(session.scalars(stmt).all())
    has_more = len(rows) > limit
    return rows[:limit], has_more


def clear_logs(session: Session, *, user_id: str | None = None) -> int:
    """Delete logs (all, or only `user_id`'s). Caller commits."""
    stmt = sa.delete(AppLog)
    if user_id is not None:
        stmt = stmt.where(AppLog.user_id == user_id)
    res = session.execute(stmt.execution_options(synchronize_session=False))
    return res.rowcount or 0


def _scrub_for_user(value: Any) -> Any:
    """Scrub server internals (paths, tracebacks, model names) for non-admin multi users."""
    from lore.web import friendly
    if isinstance(value, str):
        return friendly.scrub_text(value)
    if isinstance(value, dict):
        return {k: _scrub_for_user(v) for k, v in value.items()
                if k not in ("traceback", "model", "models", "model_usage")}
    if isinstance(value, list):
        return [_scrub_for_user(v) for v in value]
    return value


def log_out(row: AppLog, *, scrub: bool = False) -> dict:
    message = row.message
    detail = row.detail
    if scrub:
        from lore.web import friendly
        message = friendly.scrub_text(message)
        detail = _scrub_for_user(detail) if detail is not None else None
    return {
        "id": row.id,
        "created_at": row.created_at.isoformat(),
        "level": row.level,
        "category": row.category,
        "source": row.source,
        "message": message,
        "detail": detail,
        "request_id": row.request_id,
    }

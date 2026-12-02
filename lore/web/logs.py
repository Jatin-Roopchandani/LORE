"""Logs API (`/api/logs`), HTTP API logging middleware, and Python logger bridge.

Every mode gets Settings -> Logs:
- Local mode: full visibility into API results/errors, EPUB reading & book
  processing, and system warnings/errors.
- Multi-user / self-host mode:
  - Admins (`role == "admin"`): full visibility across the app (still redacted
    of API keys, passwords, tokens and cookies).
  - Regular users: their own logs only (`user_id == current_user.id`), with
    server internals (file paths, tracebacks, model names) scrubbed.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import sessionmaker

from lore.central import logs as log_store
from lore.central.models import User
from lore.tenancy import LOCAL_USER_ID, CurrentUser

if TYPE_CHECKING:
    from lore.auth.current import AuthContext

_MAX_PEEK_BYTES = 16 * 1024

# Routes that write their own rich domain-specific log rows (avoid duplicate
# generic HTTP rows unless an unhandled 5xx occurs).
_DEDICATED_EXACT = frozenset({
    "/api/books/upload",
    "/api/setup",
    "/api/me/password",
    "/auth/password",
    "/auth/password/link",
    "/auth/email",
    "/auth/email/verify",
    "/auth/logout",
})

# High-frequency background polling routes: skip healthy 2xx responses so they
# don't drown out real activity, while still logging any 4xx/5xx or error body.
_QUIET_POLL_GETS = frozenset({
    "/api/books",
    "/api/quota",
    "/api/me",
    "/api/settings",
})


def _is_dedicated_route(path: str) -> bool:
    if path in _DEDICATED_EXACT:
        return True
    if path.startswith("/auth/") and (path.endswith("/callback") or path.endswith("/start")):
        return True
    return False


def _should_skip_path(method: str, path: str) -> bool:
    if path == "/api/logs" or path.startswith("/api/logs/"):
        return True
    if path == "/healthz":
        return True
    return not (path.startswith("/api/") or path.startswith("/auth/"))


def _category_for_path(path: str) -> str:
    if path.startswith("/auth/") or path in ("/api/setup", "/api/me/password") \
            or path.startswith("/api/me/sessions"):
        return "auth"
    if path.startswith("/api/books"):
        return "epub"
    return "api"


def _json_content_type(headers) -> bool:
    for name, value in headers:
        if name.lower() == b"content-type":
            return value.split(b";")[0].strip().lower() == b"application/json"
    return False


def _sse_content_type(headers) -> bool:
    for name, value in headers:
        if name.lower() == b"content-type":
            return value.split(b";")[0].strip().lower() == b"text/event-stream"
    return False


def _summarize_json(body: bytes) -> tuple[dict | None, dict | None]:
    """Return `(error_dict, compact_result_summary)` from a JSON response body."""
    if not body or len(body) > _MAX_PEEK_BYTES:
        return None, None
    try:
        parsed = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return None, None
    if not isinstance(parsed, dict):
        if isinstance(parsed, list):
            return None, {"items": len(parsed)}
        return None, None
    err = parsed.get("error")
    if isinstance(err, dict):
        return {
            "code": str(err.get("code") or "error"),
            "message": str(err.get("message") or ""),
        }, None
    if "detail" in parsed and len(parsed) <= 2:
        return {"code": "error", "message": str(parsed["detail"])}, None
    # Keep a compact, safe summary of top-level scalar/count fields for API results.
    summary: dict = {}
    for k, v in list(parsed.items())[:10]:
        if isinstance(v, (bool, int, float)):
            summary[k] = v
        elif isinstance(v, str):
            summary[k] = v[:120]
        elif isinstance(v, list):
            summary[f"{k}_count"] = len(v)
        elif isinstance(v, dict):
            if "id" in v and isinstance(v["id"], (str, int)):
                summary[k] = v["id"]
            elif "state" in v and isinstance(v["state"], str):
                summary[k] = v["state"]
    return None, summary or None


def _resolve_scope_user(scope, multi: bool) -> str | None:
    if not multi:
        return LOCAL_USER_ID
    state = scope.get("state")
    if isinstance(state, dict):
        user = state.get("lore_user")
        if user is not None and getattr(user, "id", None):
            return str(user.id)
    # Fallback: resolve session cookie directly if auth context is available.
    app = scope.get("app")
    auth_ctx = getattr(getattr(app, "state", None), "auth", None) if app else None
    if auth_ctx is None:
        return None
    try:
        from http.cookies import SimpleCookie
        from lore.auth.cookies import SESSION_COOKIE
        from lore.auth.sessions import lookup_session
        raw_cookie = ""
        for k, v in scope.get("headers", ()):
            if k.lower() == b"cookie":
                raw_cookie = v.decode("latin-1", errors="ignore")
                break
        if not raw_cookie:
            return None
        jar = SimpleCookie()
        jar.load(raw_cookie)
        morsel = jar.get(SESSION_COOKIE)
        if morsel is None or not morsel.value:
            return None
        with auth_ctx.sessions() as db:
            found = lookup_session(db, morsel.value, auth_ctx.now())
        return found.user.id if found is not None else None
    except Exception:  # noqa: BLE001
        return None


def _safe_record(central_getter: Callable[[], sessionmaker], **kwargs) -> bool:
    try:
        sessions = central_getter()
    except Exception:  # noqa: BLE001
        return False
    return log_store.record(sessions, **kwargs)


class ApiLogMiddleware:
    """Pure-ASGI middleware: records API results and errors without buffering streams."""

    def __init__(self, app, central_getter: Callable[[], sessionmaker],
                 *, multi: bool = False) -> None:
        self.app = app
        self._central = central_getter
        self._multi = multi

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        method = scope.get("method", "GET")
        path = scope.get("path", "")
        if _should_skip_path(method, path):
            return await self.app(scope, receive, send)

        t0 = time.monotonic()
        status_code = 500
        is_json = False
        is_sse = False
        buf = bytearray()
        overflow = False

        async def tap(message):
            nonlocal status_code, is_json, is_sse, overflow
            if message["type"] == "http.response.start":
                status_code = int(message.get("status", 500))
                headers = message.get("headers", ())
                is_json = _json_content_type(headers)
                is_sse = _sse_content_type(headers)
            elif message["type"] == "http.response.body" and is_json and not overflow:
                chunk = message.get("body", b"")
                if chunk:
                    if len(buf) + len(chunk) <= _MAX_PEEK_BYTES:
                        buf.extend(chunk)
                    else:
                        overflow = True
                        buf.clear()
            await send(message)

        try:
            await self.app(scope, receive, tap)
        except Exception as exc:
            ms = round((time.monotonic() - t0) * 1000)
            uid = _resolve_scope_user(scope, self._multi)
            _safe_record(
                self._central,
                level="error",
                category=_category_for_path(path),
                source="http",
                message=f"{method} {path} failed: {type(exc).__name__}: {exc}",
                detail={"method": method, "path": path, "status": 500,
                        "duration_ms": ms, "exception": type(exc).__name__},
                user_id=uid,
            )
            raise

        # Dedicated routes emit their own domain-rich log entries; only record
        # here if they returned an unexpected 5xx.
        if _is_dedicated_route(path) and status_code < 500:
            return
        # Streaming `/api/ask` logs its complete result/error when the stream finishes.
        if path == "/api/ask" and is_sse and status_code < 400:
            return

        err, summary = _summarize_json(bytes(buf)) if (is_json and not overflow) else (None, None)
        has_error = status_code >= 400 or err is not None

        # Avoid flooding with healthy background polls.
        if method == "GET" and path in _QUIET_POLL_GETS and not has_error:
            return

        ms = round((time.monotonic() - t0) * 1000)
        uid = _resolve_scope_user(scope, self._multi)
        category = _category_for_path(path)
        detail: dict = {"method": method, "path": path, "status": status_code, "duration_ms": ms}
        if err is not None:
            detail["error"] = err
            level = "warning" if status_code in (409, 429) else "error"
            msg_part = f" — {err['message']}" if err["message"] else ""
            message = f"{method} {path} → {status_code} ({err['code']}){msg_part}"
        elif status_code >= 400:
            level = "warning" if status_code in (409, 429) else "error"
            message = f"{method} {path} → {status_code} ({ms} ms)"
        else:
            level = "info"
            if summary:
                detail["result"] = summary
            message = f"{method} {path} → {status_code} ({ms} ms)"

        _safe_record(
            self._central,
            level=level,
            category=category,
            source="http",
            message=message,
            detail=detail,
            user_id=uid,
        )


# --- Python logging bridge ----------------------------------------------------

_bridge_lock = threading.Lock()
_bridge_handler: "_AppLogHandler | None" = None


def _category_for_logger(name: str) -> str:
    if name.startswith("lore.auth"):
        return "auth"
    if name.startswith(("lore.ingest", "lore.orchestrator", "lore.worker")):
        return "epub"
    if name.startswith(("lore.inference", "lore.keys", "lore.web.ask", "lore.query")):
        return "api"
    return "system"


class _AppLogHandler(logging.Handler):
    """Captures WARNING+ records from `lore.*` loggers into `app_logs`."""

    def __init__(self, central_getter: Callable[[], sessionmaker],
                 default_user: str | None = None) -> None:
        super().__init__(level=logging.WARNING)
        self._central = central_getter
        self._default_user = default_user
        self._local = threading.local()

    def set_target(self, central_getter: Callable[[], sessionmaker],
                   default_user: str | None = None) -> None:
        self._central = central_getter
        self._default_user = default_user

    def emit(self, record: logging.LogRecord) -> None:
        if getattr(self._local, "busy", False):
            return
        self._local.busy = True
        try:
            msg = record.getMessage()
            detail: dict = {"logger": record.name, "level_name": record.levelname}
            if record.exc_text:
                detail["traceback"] = record.exc_text
            elif record.exc_info and record.exc_info[0] is not None:
                detail["traceback"] = logging.Formatter().formatException(record.exc_info)
            level = "error" if record.levelno >= logging.ERROR else "warning"
            _safe_record(
                self._central,
                level=level,
                category=_category_for_logger(record.name),
                source=record.name,
                message=msg,
                detail=detail,
                user_id=self._default_user,
            )
        except Exception:  # noqa: BLE001
            pass
        finally:
            self._local.busy = False


def install_log_handler(central_getter: Callable[[], sessionmaker],
                        *, default_user: str | None = None) -> None:
    """Attach (or retarget) the single `lore` logger handler to `central_getter`."""
    global _bridge_handler
    with _bridge_lock:
        logger = logging.getLogger("lore")
        if _bridge_handler is None:
            _bridge_handler = _AppLogHandler(central_getter, default_user=default_user)
            logger.addHandler(_bridge_handler)
        else:
            _bridge_handler.set_target(central_getter, default_user=default_user)
            if _bridge_handler not in logger.handlers:
                logger.addHandler(_bridge_handler)


# --- HTTP routes --------------------------------------------------------------

def build_logs_router(
    central: Callable[[], sessionmaker],
    current_user: Callable[[Request], CurrentUser],
    *,
    multi: bool = False,
    auth_ctx: "AuthContext | None" = None,
) -> APIRouter:
    router = APIRouter()

    def _access(request: Request) -> tuple[str | None, bool]:
        """Return `(filter_user_id, scrub)`:
        - Local mode or admin: `(None, False)` -> sees all logs unscrubbed.
        - Non-admin in multi mode: `(user.id, True)` -> sees own logs only, scrubbed.
        """
        user = current_user(request)
        if not multi:
            return None, False
        if user.is_local:
            raise HTTPException(401, "sign in required")
        is_admin = False
        if auth_ctx is not None:
            with auth_ctx.sessions() as db:
                row = db.get(User, user.id)
                is_admin = bool(row is not None and row.role == "admin" and row.status == "active")
        if is_admin:
            return None, False
        return user.id, True

    @router.get("/api/logs")
    def get_logs(
        request: Request,
        category: str | None = Query(None),
        level: str | None = Query(None),
        q: str | None = Query(None, max_length=200),
        limit: int = Query(100, ge=1, le=500),
        before: int | None = Query(None, ge=1),
    ):
        filter_user, scrub = _access(request)
        cat = category if category in log_store.CATEGORIES else None
        lvl = level if level in log_store.LEVELS else None
        with central()() as db:
            rows, has_more = log_store.list_logs(
                db, user_id=filter_user, category=cat, level=lvl,
                query=q, limit=limit, before_id=before)
        return JSONResponse(
            {
                "logs": [log_store.log_out(r, scrub=scrub) for r in rows],
                "has_more": has_more,
                "scope": "user" if filter_user is not None else "all",
            },
            headers={"Cache-Control": "no-store"},
        )

    @router.delete("/api/logs")
    def delete_logs(request: Request):
        filter_user, _scrub = _access(request)
        with central()() as db:
            cleared = log_store.clear_logs(db, user_id=filter_user)
            db.commit()
        return JSONResponse(
            {"cleared": cleared, "at": datetime.now(timezone.utc).isoformat()},
            headers={"Cache-Control": "no-store"},
        )

    return router

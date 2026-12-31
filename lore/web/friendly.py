"""What a multi-mode user may see of LORE's internals: nothing (release step 6).

In multi mode no response, stream event or error carries a model name, a
prompt, a provider's raw error, a file path, a stack trace or a key fragment.

- **Errors** keep their `code` (the UI decides its wording by code) but their
  `message` is ours: a fixed sentence per code, or, for the codes whose
  message we write ourselves from the user's own input ("no world 'Dune'"),
  that message scrubbed. A code we do not know is `internal`. Every error
  carries the request id (`request_id`), and the generic message quotes it:
  "Something went wrong. Reference: <id>".
- **Exceptions** become that generic 500 (`PublicErrors`, a pure-ASGI
  middleware, so the SSE stream is not buffered); the traceback goes to the
  server log only (redacted, lore.auth.redact).
- **Stream events**: an `error` event is mapped as above; an `answer` event
  loses its model names; every other event's text is scrubbed.

Local mode is unchanged: one user, on their own machine, sees everything.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterable

from lore import tracing

log = logging.getLogger("lore.web")

GENERIC = "Bir şeyler ters gitti. Başvuru no: {rid}"

# The message is fixed: the server's own text may name a model, a provider's
# reply, a path, or the ledger's per-model counts.
FIXED = {
    "internal": GENERIC,
    "server_error": GENERIC,
    "upstream_unavailable": "Cevap hizmeti şu an meşgul. Bir dakika sonra tekrar dene.",
    "search_unavailable": "LORE'un araması şu an çalışmıyor. Birkaç dakika sonra tekrar dene.",
    "timeout": "Bu çok uzun sürdü ve durduruldu. Daha dar bir soru dene.",
    "budget_exhausted": "Bugünün soru hakkı tükendi. Pasifik saatiyle gece yarısı yenilenir.",
    "model_refused": "Yapay zeka modeli bunu cevaplamayı reddetti. Başka bir şekilde sormayı dene.",
    # The tools' own text names the command line.
    "no_graph": "Henüz bir grafik yok. Önce bir kitap işle.",
    "cypher_rejected": "Bu sorguya izin verilmiyor.",
    "mail_failed": "E-posta gönderilemedi. Hiçbir şey değişmedi.",
    "cancelled": "Soru iptal edildi.",
    "not_a_book": "Yalnızca okunabilir metni olan EPUB ve PDF kitaplar eklenebilir.",
    "too_complex": "Bu kitap güvenle okunamayacak kadar büyük veya karmaşık. Başka bir kopya dene.",
    "encrypted": "Bu kitap korumalı (DRM ya da parola); LORE okuyamaz.",
    "unsafe_file": "Bu dosya güvenli bir EPUB'a benzemiyor; eklenmedi.",
    "too_many_pages": "Bu PDF'te çok fazla sayfa var.",
    "unauthorized": "Lütfen giriş yap.",
    "forbidden": "Buna izin verilmiyor.",
    "method_not_allowed": "Buna izin verilmiyor.",
    "invalid_request": "İstek okunamadı.",
    "unsupported": "İstek okunamadı.",
    "account_deleted": "Bu hesap silindi.",
}

# Codes whose message LORE writes itself from the request ("no world 'x'",
# "a book can be at most 50 MB"): passed on, scrubbed. The fallback is used
# when the message is empty.
PASS = {
    "not_found": "Bu artık burada değil.",
    "busy": "LORE hâlâ önceki isteğinle ilgileniyor.",
    "rate_limited": "Çok fazla istek. Biraz bekleyip tekrar dene.",
    "daily_limit": "Bugünkü sınıra ulaştın. Yarın tekrar dene.",
    "not_resumable": "Bu kitap şu an devam ettirilemiyor.",
    "processing": "Bu kitap hâlâ işleniyor.",
    "unknown_world": "Böyle bir dünya yok.",
    "invalid_world": "Bu dünya adı kullanılamaz.",
    "world_required": "Önce bir dünya seç.",
    "invalid_position": "Bu okuma konumu kaydedilemiyor.",
    "not_empty": "Bu dünyada hâlâ kitaplar var.",
    "exists": "Bu zaten var.",
    "too_many_books": "Kütüphanen dolu.",
    "too_many_books_no_key": "Kütüphanen dolu. Daha fazlası için Ayarlar'dan bir yapay zeka anahtarı ekle veya LORE'u kendin barındır.",
    "library_full": "Kütüphanenin depolaması dolu.",
    "already_added": "Bu kitap zaten kütüphanende.",
    "already_invited": "Bu kişi zaten davet edildi.",
    "signup_open": "Kayıt açık: okumaya başlamak için giriş yap.",
    "bad_upload": "Yükleme okunamadı.",
    "too_large": "Bu çok büyük.",
    "history_full": "Geçmişin dolu. Önce bazı sohbetleri sil.",
    "invalid_email": "Bu bir e-posta adresine benzemiyor.",
    "key_required": "Soru sormak ve kitapları işlemek için yapay zeka sağlayıcını bağla.",
    "key_invalid": "Yapay zeka sağlayıcın API anahtarını reddetti. Ayarlar'dan değiştir.",
    "key_format": "Bu, bu sağlayıcının API anahtarına benzemiyor.",
    "bad_request": "İstek okunamadı.",
    "confirm_mismatch": "Onay eşleşmedi.",
    "self_action": "Kendi hesabına bunu yapamazsın.",
    "current_session": "Bu cihazdan çıkmak için Çıkış yap'ı kullan.",
    "too_many_tokens": "İzin verilen en fazla anahtara sahipsin. Önce birini iptal et.",
    # Self-host mode (lore.auth.selfhost): messages written by LORE itself.
    "setup_required": "Önce yönetici hesabını oluştur.",
    "setup_done": "Yönetici hesabı zaten var. Giriş yap.",
    "setup_code": "Sunucu günlüğündeki kurulum kodunu gir.",
    "invalid_credentials": "E-posta ve parola eşleşmiyor.",
    "password_mismatch": "İki parola eşleşmiyor.",
    "weak_password": "Daha uzun bir parola seç.",
    "wrong_password": "Mevcut parolan doğru değil.",
    "link_invalid": "Bu bağlantının süresi dolmuş veya zaten kullanılmış.",
    # KOReader progress sync (lore.web.kosync): messages written by LORE itself.
    "address_refused": "Bu eşitleme sunucusu adresi burada kullanılamaz.",
    "not_configured": "Önce eşitleme sunucunu ayarla.",
}

# FastAPI's {"detail": ...} errors (HTTPException, validation) by status.
BY_STATUS = {
    400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    405: "method_not_allowed", 409: "busy", 413: "too_large", 415: "unsupported",
    422: "invalid_request", 429: "rate_limited",
}

# Model names: gemini-2.5-flash, gemma-3-27b-it, models/..., claude-sonnet-5-5,
# gpt-9-mini, o7-mini, and whatever the configuration names (lore.config),
# added by `known_models`.
_MODEL = re.compile(r"\b(?:models/)?(?:(?:gemini|gemma)-[0-9][\w.\-]*"
                    r"|claude-[a-z]+-[0-9][\w.\-]*|gpt-[0-9][\w.\-]*|o[0-9]+-[a-z][\w.\-]*)",
                    re.IGNORECASE)
_PATH = re.compile(r"(?<![\w/:])/(?:[\w.\-]+/)+[\w.\-]*")
_TRACE = re.compile(r"Traceback \(most recent call last\).*", re.DOTALL)
_FRAME = re.compile(r'File "[^"]*", line \d+')
_extra_models: set[str] = set()


def known_models(names: Iterable[str]) -> None:
    """Also scrub these configured model names (any shape)."""
    for name in names:
        if isinstance(name, str) and len(name) >= 4:
            _extra_models.add(name)


def config_models(config) -> list[str]:
    """Every model name a LoreConfig mentions (keys containing "model")."""
    found: list[str] = []

    def walk(value, key: str = "") -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, str(k))
        elif isinstance(value, (list, tuple)):
            for v in value:
                walk(v, key)
        elif isinstance(value, str) and "model" in key.lower():
            found.append(value)

    try:
        walk(config.model_dump())
    except Exception:  # noqa: BLE001 -- best effort; the regex still applies
        pass
    return found


def scrub_models(text: str) -> str:
    for name in sorted(_extra_models, key=len, reverse=True):
        if name in text:
            text = text.replace(name, "the model")
    return _MODEL.sub("the model", text)


def scrub_text(text: str) -> str:
    """No key, model name, stack trace, source location or file path."""
    from lore.auth.redact import redact_keys
    text = redact_keys(text)
    text = _TRACE.sub("", text)
    text = _FRAME.sub("", text)
    text = _PATH.sub("[path]", text)
    return scrub_models(text).strip()


def _deep(value, fn):
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, list):
        return [_deep(v, fn) for v in value]
    if isinstance(value, dict):
        return {k: _deep(v, fn) for k, v in value.items()}
    return value


def public_error(error: object, rid: str | None = None) -> dict:
    """`error` ({code, message, ...}) as a user may see it, with the request id."""
    rid = rid or tracing.current_request_id() or "unknown"
    err = error if isinstance(error, dict) else {}
    code = err.get("code") if isinstance(err.get("code"), str) else "internal"
    if code in PASS:
        raw = err.get("message")
        message = scrub_text(raw) if isinstance(raw, str) else ""
        message = message or PASS[code]
    elif code in FIXED:
        message = FIXED[code].format(rid=rid)
    else:
        code, message = "internal", GENERIC.format(rid=rid)
    out = {"code": code, "message": message, "request_id": rid}
    for extra in ("retry_after", "book_id", "resumable_at"):
        if extra in err and isinstance(err[extra], (int, float, str)):
            out[extra] = err[extra]
    return out


def public_result(result: object) -> object:
    """An answer without model names (`model`, `selection_model`)."""
    if not isinstance(result, dict):
        return result
    out = _deep(result, scrub_models)
    for key in ("model", "selection_model"):
        if key in out:
            out[key] = None
    return out


def public_event(kind: str, payload: dict, rid: str | None = None) -> dict:
    """One stream event as a multi-mode user may see it."""
    if kind == "error":
        return {**payload, "error": public_error(payload.get("error"), rid)}
    if kind == "answer":
        return {**payload, "result": public_result(payload.get("result"))}
    return _deep(payload, scrub_text)


def public_body(status: int, body: object) -> object | None:
    """A JSON body rewritten for a user, or None when it needs no change."""
    if not isinstance(body, dict):
        return None
    rid = tracing.current_request_id()
    if isinstance(body.get("error"), dict):
        return {**body, "error": public_error(body["error"], rid)}
    if status >= 400 and "detail" in body:
        detail = body["detail"]
        code = BY_STATUS.get(status, "internal" if status >= 500 else "bad_request")
        # A validation error lists the request's own values: never echoed.
        text = detail if isinstance(detail, str) and status != 422 else ""
        err = public_error({"code": code, "message": text}, rid)
        return {"error": err, "detail": err["message"]}
    return None


def _json_type(headers) -> bool:
    for name, value in headers:
        if name.lower() == b"content-type":
            return value.split(b";")[0].strip().lower() == b"application/json"
    return False


class PublicErrors:
    """Pure ASGI: an unhandled exception is a friendly 500 with the request id
    (never a traceback), and every JSON body with an error is rewritten by
    `public_body`. Install it INSIDE `RequestId`, so the id is bound."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = False
        held: dict | None = None
        chunks: list[bytes] = []

        async def filtered(message):
            nonlocal started, held
            if message["type"] == "http.response.start":
                started = True
                if _json_type(message.get("headers", [])):
                    held = message
                    return
                return await send(message)
            if message["type"] == "http.response.body" and held is not None:
                chunks.append(message.get("body", b""))
                if message.get("more_body"):
                    return
                status = held["status"]
                body = b"".join(chunks)
                try:
                    rewritten = public_body(status, json.loads(body)) if body else None
                except ValueError:
                    rewritten = None
                if rewritten is not None:
                    body = json.dumps(rewritten).encode()
                headers = [(k, v) for k, v in held.get("headers", [])
                           if k.lower() != b"content-length"]
                headers.append((b"content-length", str(len(body)).encode()))
                await send({**held, "headers": headers})
                return await send({"type": "http.response.body", "body": body})
            return await send(message)

        try:
            await self.app(scope, receive, filtered)
        except Exception:
            log.exception("unhandled error")
            if started and held is None:
                raise  # a stream was under way: nothing friendly can be sent now
            err = public_error({"code": "internal"})
            body = json.dumps({"error": err, "detail": err["message"]}).encode()
            await send({"type": "http.response.start", "status": 500,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode()),
                                    (b"cache-control", b"no-store")]})
            await send({"type": "http.response.body", "body": body})

"""BookOrbit OPDS in the web app: list/search the catalogue and add a book.

* GET /api/opds: whether BookOrbit is configured.
* GET /api/opds/list?q=&href=: catalogue entries (navigation or EPUB).
* POST /api/opds/add {"href", "world"}: download the EPUB and add it the same
  way an upload does (lore.web.upload). The original bytes are stored
  unchanged.

The browser never talks to BookOrbit: credentials stay on the server, and
every fetch is locked to the configured origin (lore.opds.net).
"""
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass
from pathlib import Path as FsPath
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from lore.db.sqlite import open_db
from lore.ingest.upload_check import sniff
from lore.opds.net import FetchError, Fetcher, TooBig
from lore.opds.parse import (
    MAX_FEED_BYTES, FeedRefused, fill_search, parse_feed, parse_opensearch,
)
from lore.opds.settings import OpdsSettings
from lore.web.upload import UploadDeps, UploadGate, _error, add_received, display_name, new_part

_MAX_QUERY = 200
_EPUB_TYPES = frozenset({"application/epub+zip", "application/epub"})
ATOM_ACCEPT = "application/atom+xml, application/xml;q=0.9, */*;q=0.1"


@dataclass
class OpdsService:
    settings: OpdsSettings
    transport: object | None = None
    resolve: object | None = None

    def fetcher(self) -> Fetcher:
        return Fetcher(self.settings, self.transport, resolve=self.resolve)


class AddOpds(BaseModel):
    model_config = ConfigDict(extra="forbid")
    href: str = Field(min_length=1, max_length=2000)
    world: str | None = Field(default=None, max_length=200)


def _entry_out(entry) -> dict:
    download = entry.epub_href
    nav = entry.nav_href
    kind = "book" if download else "nav"
    href = download or nav or ""
    return {"id": entry.id, "title": entry.title, "authors": entry.authors,
            "kind": kind, "href": href, "download": download}


def _suitable_epub(content_type: str, filename: str, href: str) -> bool:
    kind = (content_type or "").split(";", 1)[0].strip().lower()
    if kind in _EPUB_TYPES:
        return True
    for name in (filename, urlsplit(href).path):
        if name.lower().endswith(".epub"):
            return True
    return False


def _md5_duplicate(cfg, digest: str) -> str | None:
    conn = open_db(cfg.sqlite_path)
    try:
        rows = conn.execute("SELECT id, file_path FROM books").fetchall()
    finally:
        conn.close()
    for book_id, path in rows:
        if not path:
            continue
        try:
            data = FsPath(path)
            if not data.is_file():
                continue
            h = hashlib.md5(usedforsecurity=False)
            with data.open("rb") as f:
                while block := f.read(1 << 20):
                    h.update(block)
            if h.hexdigest() == digest:
                return book_id
        except OSError:
            continue
    return None


def _hashes(path: FsPath) -> tuple[str, str]:
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            sha.update(block)
            md5.update(block)
    return sha.hexdigest()[:16], md5.hexdigest()


def build_opds_router(deps: UploadDeps, gate: UploadGate, service: OpdsService) -> APIRouter:
    router = APIRouter()

    def off() -> JSONResponse | None:
        if not service.settings.enabled:
            return _error(404, "not_found", "BookOrbit is not configured on this server")
        return None

    def fail(exc: Exception) -> JSONResponse:
        if isinstance(exc, TooBig):
            mb = deps.settings.max_file_bytes // (1024 * 1024)
            return _error(413, "too_large", f"a book can be at most {mb} MB")
        if isinstance(exc, FetchError):
            status = 401 if exc.code == "opds_unauthorized" else (
                403 if exc.code == "opds_forbidden" else 502)
            if exc.code == "not_found":
                status = 404
            return _error(status, exc.code, str(exc))
        if isinstance(exc, FeedRefused):
            return _error(502, "opds_bad_feed", str(exc))
        return _error(502, "opds_unavailable", "BookOrbit did not answer")

    @router.get("/api/opds")
    def opds_status(request: Request):
        deps.current_user(request)
        return {"enabled": bool(service.settings.enabled)}

    @router.get("/api/opds/list")
    def opds_list(request: Request, q: str = "", href: str = ""):
        deps.current_user(request)
        if (refused := off()) is not None:
            return refused
        query = q.strip()[:_MAX_QUERY]
        start = href.strip() or service.settings.catalog
        fetcher = service.fetcher()
        try:
            feed = _load_feed(fetcher, start)
            if query:
                feed = _search(fetcher, feed, query)
            entries = [_entry_out(e) for e in feed.entries if e.epub_href or e.nav_href]
            return {"title": feed.title, "entries": entries, "next": feed.next_href}
        except (FetchError, FeedRefused, TooBig) as exc:
            return fail(exc)
        finally:
            fetcher.close()

    @router.post("/api/opds/add")
    async def opds_add(request: Request, body: AddOpds):
        user = deps.current_user(request)
        cfg = deps.library_of(user)
        if (refused := off()) is not None:
            return refused
        return await gate.run(user, cfg, lambda: _add(user, cfg, body))

    async def _add(user, cfg, body: AddOpds):
        max_bytes = deps.settings.max_file_bytes
        part = new_part(cfg)
        if isinstance(part, JSONResponse):
            return part
        fetcher = service.fetcher()
        try:
            try:
                ctype, filename, head, size = await asyncio.to_thread(
                    fetcher.download, body.href, part, max_bytes=max_bytes)
            except (FetchError, TooBig) as exc:
                return fail(exc)
            if size == 0 or sniff(head) != "epub":
                return _error(400, "not_a_book", "only EPUB books can be added from BookOrbit")
            if not _suitable_epub(ctype, filename, body.href):
                return _error(400, "not_a_book", "only EPUB books can be added from BookOrbit")
            display = display_name(filename if filename.lower().endswith(".epub")
                                   else f"{filename}.epub")
            book_id, md5 = await asyncio.to_thread(_hashes, part)
            dup = await asyncio.to_thread(_md5_duplicate, cfg, md5)
            if dup:
                return _error(409, "already_added", "this book is already in your library",
                              book_id=dup)
            return await add_received(
                deps, user, cfg, part, display, "epub", book_id, body.world,
                source="opds")
        finally:
            fetcher.close()
            part.unlink(missing_ok=True)

    return router


def _load_feed(fetcher: Fetcher, url: str):
    data, _ctype = fetcher.get_bytes(url, max_bytes=MAX_FEED_BYTES, accept=ATOM_ACCEPT)
    return parse_feed(data, url)


def _search(fetcher: Fetcher, feed, query: str):
    template = None
    if feed.search_href:
        data, ctype = fetcher.get_bytes(
            feed.search_href, max_bytes=MAX_FEED_BYTES,
            accept="application/opensearchdescription+xml, application/atom+xml, */*;q=0.1")
        kind = (ctype or "").lower()
        if "opensearch" in kind or b"OpenSearchDescription" in data[:400]:
            template = parse_opensearch(data, feed.search_href)
        elif b"<feed" in data[:400] or b":feed" in data[:400]:
            return parse_feed(data, feed.search_href)
        else:
            template = feed.search_href
    if template is None:
        # BookOrbit search: /api/v1/opds/catalog?q=
        root = fetcher.settings.catalog.rstrip("/")
        template = root + "/catalog?q={searchTerms}"
    url = fill_search(template, query)
    return _load_feed(fetcher, url)

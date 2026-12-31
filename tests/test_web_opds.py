"""BookOrbit OPDS in the web app: list, import, limits, duplicates, unconfigured."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from lore.config import LoreConfig
from lore.db.sqlite import open_db
from lore.ingest.upload_check import Limits
from lore.kosync.hashing import partial_md5
from lore.opds.settings import OpdsSettings
from lore.web.app import create_app
from lore.web.limits import UPLOAD_FILE_BYTES
from lore.web.upload import UploadSettings
from tests.fixtures import make_epub
from tests.test_web_upload import auto_process

NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)
BASE = "https://books.test"
CATALOG = BASE + "/api/v1/opds"


def epub_bytes(tmp_path: Path, title: str = "The Orbit") -> bytes:
    path = make_epub(tmp_path / f"{title}.epub", title, "An Author",
                     [("One", "<p>" + " ".join(f"{title} word {i}." for i in range(60)) + "</p>")])
    return path.read_bytes()


def feed_xml(entries: str) -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>BookOrbit</title>
  <link rel="search" href="{CATALOG}/search.xml" type="application/opensearchdescription+xml"/>
  {entries}
</feed>
""".encode()


BOOK_ENTRY = f"""
  <entry>
    <id>urn:book:1</id>
    <title>The Orbit</title>
    <author><name>An Author</name></author>
    <link rel="http://opds-spec.org/acquisition" type="application/epub+zip"
          href="{CATALOG}/download/1.epub"/>
  </entry>
"""

OSD = f"""<?xml version="1.0"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
  <Url type="application/atom+xml" template="{CATALOG}/catalog?q={{searchTerms}}"/>
</OpenSearchDescription>
""".encode()


class FakeOrbit:
    def __init__(self, files: dict[str, tuple[bytes, str]]):
        self.files = files
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        key = request.url.path
        if request.url.query:
            key = key + "?" + str(request.url.query)
        if request.url.path.endswith("/catalog") and request.url.params.get("q"):
            hit = self.files.get("search:" + request.url.params["q"])
            if hit:
                return httpx.Response(200, content=hit[0], headers={"Content-Type": hit[1]})
        item = self.files.get(request.url.path)
        if item is None:
            return httpx.Response(404)
        body, ctype = item
        headers = {"Content-Type": ctype}
        if ctype.startswith("application/epub"):
            headers["Content-Disposition"] = 'attachment; filename="The_Orbit.epub"'
        return httpx.Response(200, content=body, headers=headers)


def settings() -> OpdsSettings:
    return OpdsSettings(enabled=True, base_url=BASE, catalog=CATALOG,
                        username="opds", password="not-a-real-secret")


def public(_host, _port):
    return ["1.1.1.1"]


def books_of(cfg: LoreConfig) -> list[dict]:
    conn = open_db(cfg.sqlite_path)
    try:
        return [dict(zip(("id", "title", "file_path", "source"), r)) for r in conn.execute(
            "SELECT id, title, file_path, source FROM books ORDER BY created_at")]
    finally:
        conn.close()


@pytest.fixture
def orbit_epub(tmp_path):
    return epub_bytes(tmp_path)


@pytest.fixture
def local(tmp_path, orbit_epub):
    fake = FakeOrbit({
        "/api/v1/opds": (feed_xml(BOOK_ENTRY), "application/atom+xml"),
        "/api/v1/opds/search.xml": (OSD, "application/opensearchdescription+xml"),
        "/api/v1/opds/download/1.epub": (orbit_epub, "application/epub+zip"),
        "search:orbit": (feed_xml(BOOK_ENTRY), "application/atom+xml"),
    })
    cfg = LoreConfig(data_dir=tmp_path / "lib")
    app = create_app(cfg, stages_factory=lambda c: [], clock=lambda: NOW,
                     upload_settings=UploadSettings(checks=Limits(max_pages=50)),
                     opds_settings=settings(),
                     opds_transport=httpx.MockTransport(fake.handler),
                     opds_resolve=public)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    auto_process(client)
    return client, cfg, fake, orbit_epub


def test_unconfigured_status_and_hidden_feature(tmp_path, monkeypatch):
    monkeypatch.delenv("LORE_OPDS_BASE_URL", raising=False)
    cfg = LoreConfig(data_dir=tmp_path / "lib")
    client = TestClient(create_app(cfg, stages_factory=lambda c: [], clock=lambda: NOW),
                        base_url="http://127.0.0.1:8766")
    assert client.get("/api/opds").json() == {"enabled": False}
    r = client.get("/api/opds/list")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.post("/api/opds/add", json={"href": CATALOG + "/download/1.epub"})
    assert r.status_code == 404


def test_list_and_search(local):
    client, _, fake, _ = local
    assert client.get("/api/opds").json() == {"enabled": True}
    body = client.get("/api/opds/list").json()
    assert body["entries"][0]["title"] == "The Orbit"
    assert body["entries"][0]["kind"] == "book"
    found = client.get("/api/opds/list", params={"q": "orbit"}).json()
    assert found["entries"][0]["download"].endswith("/download/1.epub")
    assert any(r.headers.get("authorization", "").startswith("Basic ") for r in fake.requests)


def test_import_preserves_bytes_and_md5(local):
    client, cfg, _, original = local
    r = client.post("/api/opds/add", json={"href": CATALOG + "/download/1.epub", "world": "Orbit"})
    assert r.status_code == 202, r.text
    (book,) = books_of(cfg)
    stored = Path(book["file_path"]).read_bytes()
    assert stored == original
    assert hashlib.md5(stored, usedforsecurity=False).hexdigest() == hashlib.md5(
        original, usedforsecurity=False).hexdigest()
    assert partial_md5(Path(book["file_path"])) == partial_md5_bytes(original, cfg)
    assert book["source"] == "opds"


def partial_md5_bytes(data: bytes, cfg: LoreConfig) -> str:
    path = cfg.data_dir / "orig.epub"
    path.write_bytes(data)
    return partial_md5(path)


def test_duplicate_book_by_md5(local):
    client, cfg, _, _ = local
    first = client.post("/api/opds/add", json={"href": CATALOG + "/download/1.epub"})
    assert first.status_code == 202, first.text
    again = client.post("/api/opds/add", json={"href": CATALOG + "/download/1.epub"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "already_added"
    assert again.json()["book_id"] == first.json()["book_id"]
    assert len(books_of(cfg)) == 1


def test_magic_bytes_and_type_are_required(tmp_path, orbit_epub):
    fake = FakeOrbit({
        "/api/v1/opds/download/bad": (b"not-an-epub", "application/epub+zip"),
        "/api/v1/opds/download/html": (orbit_epub, "text/html"),
    })
    cfg = LoreConfig(data_dir=tmp_path / "lib")
    app = create_app(cfg, stages_factory=lambda c: [], clock=lambda: NOW,
                     upload_settings=UploadSettings(checks=Limits(max_pages=50)),
                     opds_settings=settings(),
                     opds_transport=httpx.MockTransport(fake.handler),
                     opds_resolve=public)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    r = client.post("/api/opds/add", json={"href": CATALOG + "/download/bad"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "not_a_book"
    r = client.post("/api/opds/add", json={"href": CATALOG + "/download/html"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "not_a_book"


def test_fifty_megabyte_limit(tmp_path):
    huge = b"PK" + b"\x00" * (UPLOAD_FILE_BYTES + 10)
    fake = FakeOrbit({
        "/api/v1/opds/download/huge.epub": (huge, "application/epub+zip"),
    })
    cfg = LoreConfig(data_dir=tmp_path / "lib")
    app = create_app(cfg, stages_factory=lambda c: [], clock=lambda: NOW,
                     opds_settings=settings(),
                     opds_transport=httpx.MockTransport(fake.handler),
                     opds_resolve=public)
    client = TestClient(app, base_url="http://127.0.0.1:8766")
    r = client.post("/api/opds/add", json={"href": CATALOG + "/download/huge.epub"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "too_large"


def test_add_refuses_a_foreign_href(local):
    client, _, fake, _ = local
    r = client.post("/api/opds/add", json={"href": "https://evil.test/book.epub"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "opds_forbidden"
    assert fake.requests == [] or all("evil.test" not in str(req.url) for req in fake.requests)

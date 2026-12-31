"""SSRF and redirect checks for the BookOrbit fetcher (lore.opds.net)."""
from __future__ import annotations

import httpx
import pytest

from lore.opds.net import FetchError, Fetcher
from lore.opds.settings import OpdsSettings

BASE = "https://books.test"


def settings() -> OpdsSettings:
    return OpdsSettings(enabled=True, base_url=BASE, catalog=BASE + "/api/v1/opds",
                        username="opds", password="secret-secret")


def public(_host, _port):
    return ["1.1.1.1"]


def fetcher(handler, resolve=public) -> Fetcher:
    return Fetcher(settings(), httpx.MockTransport(handler), resolve=resolve)


def test_only_the_configured_origin_is_fetched():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=b"<feed/>")

    f = fetcher(handler)
    body, _ = f.get_bytes(BASE + "/api/v1/opds", max_bytes=1000, accept="*/*")
    assert body == b"<feed/>"
    with pytest.raises(FetchError, match="refusing"):
        f.get_bytes("https://evil.test/api/v1/opds", max_bytes=1000, accept="*/*")
    with pytest.raises(FetchError, match="HTTPS"):
        f.get_bytes("http://books.test/api/v1/opds", max_bytes=1000, accept="*/*")
    assert seen == [BASE + "/api/v1/opds"]
    f.close()


def test_a_redirect_to_another_host_is_refused():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/opds":
            return httpx.Response(302, headers={"Location": "https://evil.test/steal"})
        return httpx.Response(200, content=b"no")

    f = fetcher(handler)
    with pytest.raises(FetchError, match="refusing"):
        f.get_bytes(BASE + "/api/v1/opds", max_bytes=1000, accept="*/*")
    f.close()


def test_a_public_host_that_resolves_private_is_refused():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"no")

    f = fetcher(handler, resolve=lambda h, p: ["127.0.0.1"])
    with pytest.raises(FetchError, match="private"):
        f.get_bytes(BASE + "/api/v1/opds", max_bytes=1000, accept="*/*")
    f.close()

    f = fetcher(handler, resolve=lambda h, p: ["10.0.0.8"])
    with pytest.raises(FetchError, match="private"):
        f.check(BASE + "/api/v1/opds")
    f.close()

    f = fetcher(handler, resolve=lambda h, p: ["169.254.169.254"])
    with pytest.raises(FetchError, match="private"):
        f.check(BASE + "/x")
    f.close()


def test_basic_auth_is_sent_when_configured():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization", ""))
        return httpx.Response(200, content=b"<feed/>")

    f = fetcher(handler)
    f.get_bytes(BASE + "/api/v1/opds", max_bytes=1000, accept="*/*")
    assert seen[0].startswith("Basic ")
    f.close()

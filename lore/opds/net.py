"""The one HTTP client that may talk to the configured BookOrbit origin.

Only that origin is allowed. Redirects to another host or scheme are refused.
When the base URL is HTTPS, HTTP is refused. A public hostname that resolves
to a private, loopback or link-local address is refused (DNS rebinding). A
base URL that is itself a private address (a LAN BookOrbit) may use that
address only.
"""
from __future__ import annotations

import ipaddress
import os
import socket
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

from lore import __version__
from lore.opds.settings import OpdsSettings, origin_of

USER_AGENT = f"LORE/{__version__} (+https://github.com/lyldz/varak-lore)"
_MAX_REDIRECTS = 3
_CHUNK = 64 * 1024
Resolver = Callable[[str, int], list[str]]


class FetchError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, code: str = "opds_unavailable") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


class TooBig(FetchError):
    def __init__(self) -> None:
        super().__init__("the file is too large", 200, "too_large")


def _system_resolve(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(info[4][0] for info in infos))


def _ip(text: str) -> ipaddress._BaseAddress | None:
    try:
        ip = ipaddress.ip_address(text.split("%", 1)[0].strip("[]"))
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address):
        mapped = ip.ipv4_mapped or ip.sixtofour
        if mapped is not None:
            ip = mapped
    return ip


def _unexpected_private(ip: ipaddress._BaseAddress) -> bool:
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
            or ip.is_reserved or ip.is_unspecified or not ip.is_global)


class Fetcher:
    def __init__(self, settings: OpdsSettings, transport: httpx.BaseTransport | None = None,
                 *, timeout: float = 60.0, resolve: Resolver | None = None) -> None:
        if not settings.enabled:
            raise FetchError("BookOrbit is not configured", code="not_found")
        self.settings = settings
        self.allowed = origin_of(settings.base_url)
        self.resolve = resolve or _system_resolve
        self._configured_private = self._host_is_private_literal(self.allowed[1])
        auth = None
        if settings.username:
            auth = (settings.username, settings.password)
        self._client = httpx.Client(
            transport=transport, follow_redirects=False, auth=auth,
            timeout=httpx.Timeout(timeout, connect=20.0),
            headers={"User-Agent": USER_AGENT})

    @staticmethod
    def _host_is_private_literal(host: str) -> bool:
        ip = _ip(host)
        return bool(ip) and _unexpected_private(ip)

    def close(self) -> None:
        self._client.close()

    def check(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme not in ("https", "http") or not parts.hostname:
            raise FetchError("refusing a non-http address", code="opds_forbidden")
        if parts.username or parts.password:
            raise FetchError("refusing an address with a login", code="opds_forbidden")
        if self.settings.https_only and parts.scheme != "https":
            raise FetchError("BookOrbit is HTTPS; refusing an HTTP address",
                             code="opds_forbidden")
        if origin_of(url) != self.allowed:
            raise FetchError(f"refusing to fetch from {parts.hostname!r}",
                             code="opds_forbidden")
        self._check_addresses(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))

    def _check_addresses(self, host: str, port: int) -> None:
        literal = _ip(host)
        if literal is not None:
            addresses = [literal]
        else:
            try:
                resolved = self.resolve(host, port)
            except OSError:
                raise FetchError(f"could not resolve {host!r}", code="opds_unavailable") from None
            addresses = []
            for text in resolved:
                ip = _ip(text)
                if ip is None:
                    raise FetchError("refusing an unreadable address", code="opds_forbidden")
                addresses.append(ip)
        if not addresses:
            raise FetchError(f"could not resolve {host!r}", code="opds_unavailable")
        if self._configured_private:
            allowed_ips = set()
            cfg_host = self.allowed[1]
            cfg_lit = _ip(cfg_host)
            if cfg_lit is not None:
                allowed_ips.add(cfg_lit)
            else:
                try:
                    for text in self.resolve(cfg_host, self.allowed[2]):
                        ip = _ip(text)
                        if ip is not None:
                            allowed_ips.add(ip)
                except OSError:
                    raise FetchError("could not resolve the BookOrbit host",
                                     code="opds_unavailable") from None
            if any(ip not in allowed_ips for ip in addresses):
                raise FetchError("refusing an unexpected private address",
                                 code="opds_forbidden")
            return
        if any(_unexpected_private(ip) for ip in addresses):
            raise FetchError("refusing a private address", code="opds_forbidden")

    def get_bytes(self, url: str, *, max_bytes: int, accept: str) -> tuple[bytes, str]:
        self.check(url)
        status, headers, body = self._read(url, max_bytes, accept)
        if status == 401:
            raise FetchError("BookOrbit refused the OPDS login", 401, "opds_unauthorized")
        if status != 200:
            raise FetchError(f"HTTP {status}", status)
        return body, headers.get("content-type", "")

    def download(self, url: str, dest: Path, *, max_bytes: int) -> tuple[str, str, bytes, int]:
        """Stream `url` into `dest`. Returns (content_type, filename, head, size)."""
        self.check(url)
        current = url
        try:
            for _ in range(_MAX_REDIRECTS + 1):
                with self._client.stream("GET", current, headers={
                    "Accept": "application/epub+zip, application/octet-stream;q=0.8, */*;q=0.1",
                }) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        target = urljoin(current, resp.headers.get("location", ""))
                        self.check(target)
                        current = target
                        continue
                    if resp.status_code == 401:
                        raise FetchError("BookOrbit refused the OPDS login", 401,
                                         "opds_unauthorized")
                    if resp.status_code != 200:
                        raise FetchError(f"HTTP {resp.status_code}", resp.status_code)
                    declared = resp.headers.get("content-length", "")
                    if declared.isdigit() and int(declared) > max_bytes:
                        raise TooBig()
                    filename = _filename(resp.headers.get("content-disposition", ""), current)
                    ctype = resp.headers.get("content-type", "")
                    head, size = self._save(resp, dest, max_bytes)
                    return ctype, filename, head, size
            raise FetchError("too many redirects")
        except FetchError:
            dest.unlink(missing_ok=True)
            raise
        except httpx.HTTPError as exc:
            dest.unlink(missing_ok=True)
            raise FetchError(f"no answer: {type(exc).__name__}") from None

    def _read(self, url: str, max_bytes: int, accept: str) -> tuple[int, httpx.Headers, bytes]:
        current = url
        try:
            for _ in range(_MAX_REDIRECTS + 1):
                with self._client.stream("GET", current, headers={"Accept": accept}) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        target = urljoin(current, resp.headers.get("location", ""))
                        self.check(target)
                        current = target
                        continue
                    chunks: list[bytes] = []
                    size = 0
                    for chunk in resp.iter_bytes(_CHUNK):
                        size += len(chunk)
                        if size > max_bytes:
                            raise FetchError("the catalogue feed is too large")
                        chunks.append(chunk)
                    return resp.status_code, resp.headers, b"".join(chunks)
            raise FetchError("too many redirects")
        except FetchError:
            raise
        except httpx.HTTPError as exc:
            raise FetchError(f"no answer: {type(exc).__name__}") from None

    @staticmethod
    def _save(resp: httpx.Response, dest: Path, max_bytes: int) -> tuple[bytes, int]:
        dest.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        head = b""
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as out:
                for chunk in resp.iter_bytes(_CHUNK):
                    size += len(chunk)
                    if size > max_bytes:
                        raise TooBig()
                    if len(head) < 8:
                        head = (head + chunk)[:8]
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
        return head, size


def _filename(disposition: str, url: str) -> str:
    if "filename=" in disposition.lower():
        raw = disposition.split("filename=", 1)[1].strip().strip("\"'")
        name = raw.split(";", 1)[0].strip().strip("\"'")
        if name:
            return name
    path = urlsplit(url).path.rsplit("/", 1)[-1]
    return path or "book.epub"

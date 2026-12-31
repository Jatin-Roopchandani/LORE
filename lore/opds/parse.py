"""Parse OPDS Atom (and OpenSearch) with DTD and entities refused.

Python's ElementTree does not fetch external entities, but a document that
declares a DTD or an entity is still rejected before parse: the catalogue is
untrusted XML from the network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin
from xml.etree import ElementTree

MAX_FEED_BYTES = 2 * 1024 * 1024
_FORBIDDEN = re.compile(rb"<!DOCTYPE|<!ENTITY", re.I)
_EPUB_TYPES = frozenset({
    "application/epub+zip",
    "application/epub",
})
_ACQ_RELS = (
    "http://opds-spec.org/acquisition",
    "http://opds-spec.org/acquisition/open-access",
    "http://opds-spec.org/acquisition/borrow",
    "http://opds-spec.org/acquisition/buy",
    "http://opds-spec.org/acquisition/sample",
)


class FeedRefused(ValueError):
    """The catalogue XML is not a safe OPDS feed."""


@dataclass
class Link:
    href: str
    rel: str = ""
    type: str = ""
    title: str = ""


@dataclass
class Entry:
    id: str
    title: str
    authors: list[str] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)

    @property
    def epub_href(self) -> str | None:
        for link in self.links:
            kind = (link.type or "").split(";", 1)[0].strip().lower()
            rel = link.rel or ""
            acq = rel in _ACQ_RELS or rel.startswith("http://opds-spec.org/acquisition")
            if acq and (kind in _EPUB_TYPES or link.href.lower().endswith(".epub")):
                return link.href
        for link in self.links:
            kind = (link.type or "").split(";", 1)[0].strip().lower()
            if kind in _EPUB_TYPES:
                return link.href
        return None

    @property
    def nav_href(self) -> str | None:
        if self.epub_href:
            return None
        for link in self.links:
            rel = link.rel or ""
            kind = (link.type or "").lower()
            if rel in ("subsection", "subsection/", "start", "related"):
                return link.href
            if "atom+xml" in kind or "opds-catalog" in kind:
                return link.href
            if rel in ("", "alternate") and link.href:
                return link.href
        return None


@dataclass
class Feed:
    title: str
    entries: list[Entry]
    links: list[Link]
    search_href: str | None = None
    next_href: str | None = None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if tag else ""


def _text(el: ElementTree.Element | None) -> str:
    if el is None or el.text is None:
        return ""
    return " ".join(el.text.split())


def parse_xml(data: bytes) -> ElementTree.Element:
    if not data:
        raise FeedRefused("the catalogue feed is empty")
    if len(data) > MAX_FEED_BYTES:
        raise FeedRefused("the catalogue feed is too large")
    if _FORBIDDEN.search(data):
        raise FeedRefused("the catalogue feed must not declare a DTD or entities")
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise FeedRefused("the catalogue feed is not readable XML") from exc


def _links(parent: ElementTree.Element, base: str) -> list[Link]:
    out: list[Link] = []
    for child in parent:
        if _local(child.tag) != "link":
            continue
        href = (child.get("href") or "").strip()
        if not href:
            continue
        out.append(Link(href=urljoin(base, href), rel=(child.get("rel") or "").strip(),
                        type=(child.get("type") or "").strip(),
                        title=(child.get("title") or "").strip()))
    return out


def parse_feed(data: bytes, base: str) -> Feed:
    root = parse_xml(data)
    if _local(root.tag) not in ("feed", "entry"):
        raise FeedRefused("the catalogue is not an OPDS Atom feed")
    title = ""
    entries: list[Entry] = []
    links = _links(root, base)
    for child in root:
        name = _local(child.tag)
        if name == "title" and not title:
            title = _text(child)
        elif name == "entry":
            entries.append(_entry(child, base))
    if _local(root.tag) == "entry":
        entries.append(_entry(root, base))
    search = next((ln.href for ln in links if ln.rel == "search"), None)
    nxt = next((ln.href for ln in links if ln.rel == "next"), None)
    return Feed(title=title, entries=entries, links=links, search_href=search, next_href=nxt)


def _entry(el: ElementTree.Element, base: str) -> Entry:
    ident, title = "", ""
    authors: list[str] = []
    for child in el:
        name = _local(child.tag)
        if name == "id" and not ident:
            ident = _text(child)
        elif name == "title" and not title:
            title = _text(child)
        elif name == "author":
            for part in child:
                if _local(part.tag) == "name":
                    who = _text(part)
                    if who:
                        authors.append(who)
    links = _links(el, base)
    return Entry(id=ident or title, title=title or ident, authors=authors, links=links)


def parse_opensearch(data: bytes, base: str) -> str | None:
    """The Atom search template from an OpenSearch description, or None."""
    root = parse_xml(data)
    if _local(root.tag) != "OpenSearchDescription":
        return None
    fallback = None
    for child in root:
        if _local(child.tag) != "Url":
            continue
        template = (child.get("template") or "").strip()
        if not template:
            continue
        kind = (child.get("type") or "").lower()
        href = urljoin(base, template)
        if "atom" in kind or "opds" in kind:
            return href
        fallback = fallback or href
    return fallback


def fill_search(template: str, query: str) -> str:
    from urllib.parse import quote
    q = quote(query, safe="")
    if "{searchTerms}" in template:
        return template.replace("{searchTerms}", q)
    if "{searchTerms?}" in template:
        return template.replace("{searchTerms?}", q)
    sep = "&" if "?" in template else "?"
    return f"{template}{sep}q={q}"

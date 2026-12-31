"""OPDS Atom parse and XXE/DTD rejection (lore.opds.parse)."""
from __future__ import annotations

import pytest

from lore.opds.parse import FeedRefused, fill_search, parse_feed, parse_opensearch, parse_xml

BASE = "https://books.test/api/v1/opds"

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>BookOrbit</title>
  <link rel="search" href="/api/v1/opds/search.xml" type="application/opensearchdescription+xml"/>
  <entry>
    <id>urn:book:1</id>
    <title>A Study in Scarlet</title>
    <author><name>Arthur Conan Doyle</name></author>
    <link rel="http://opds-spec.org/acquisition" type="application/epub+zip"
          href="/api/v1/opds/download/1"/>
  </entry>
  <entry>
    <id>nav-all</id>
    <title>All Books</title>
    <link rel="subsection" type="application/atom+xml;profile=opds-catalog"
          href="/api/v1/opds/catalog"/>
  </entry>
</feed>
"""

XXE = b"""<?xml version="1.0"?>
<!DOCTYPE feed [
  <!ENTITY xxe SYSTEM "file:///etc/passwd">
]>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>&xxe;</title>
</feed>
"""

OSD = b"""<?xml version="1.0"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
  <Url type="application/atom+xml" template="/api/v1/opds/catalog?q={searchTerms}"/>
</OpenSearchDescription>
"""


def test_parse_lists_books_and_navigation():
    feed = parse_feed(FEED, BASE)
    assert feed.title == "BookOrbit"
    assert feed.search_href == "https://books.test/api/v1/opds/search.xml"
    book, nav = feed.entries
    assert book.title == "A Study in Scarlet"
    assert book.authors == ["Arthur Conan Doyle"]
    assert book.epub_href == "https://books.test/api/v1/opds/download/1"
    assert nav.nav_href == "https://books.test/api/v1/opds/catalog"
    assert nav.epub_href is None


def test_xxe_and_dtd_are_rejected():
    with pytest.raises(FeedRefused, match="DTD or entities"):
        parse_xml(XXE)
    with pytest.raises(FeedRefused, match="DTD or entities"):
        parse_feed(XXE, BASE)
    sneaky = FEED.replace(b"<title>BookOrbit</title>",
                          b"<!DOCTYPE feed><title>BookOrbit</title>")
    with pytest.raises(FeedRefused, match="DTD or entities"):
        parse_feed(sneaky, BASE)


def test_opensearch_template_and_fill():
    template = parse_opensearch(OSD, BASE)
    assert template == "https://books.test/api/v1/opds/catalog?q={searchTerms}"
    assert fill_search(template, "doyle scarlett") == (
        "https://books.test/api/v1/opds/catalog?q=doyle%20scarlett")

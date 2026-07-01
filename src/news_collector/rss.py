from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import logging
from time import struct_time
from typing import Any

import feedparser

from news_collector.models import FeedSource

logger = logging.getLogger(__name__)


def parse_feed(source: FeedSource, limit: int | None = None) -> list[dict[str, Any]]:
    logger.info("rss fetch start source=%s url=%s limit=%s", source.id, source.rss_url, limit)
    parsed = feedparser.parse(source.rss_url)
    entries = parsed.entries[:limit] if limit is not None else parsed.entries
    logger.info("rss fetch done source=%s entries=%d total_entries=%d", source.id, len(entries), len(parsed.entries))
    return [normalize_entry(source, entry) for entry in entries]


def iter_feed_entries(
    sources: Iterable[FeedSource],
    limit_per_feed: int | None = None,
) -> Iterable[dict[str, Any]]:
    for source in sources:
        yield from parse_feed(source, limit=limit_per_feed)


def normalize_entry(source: FeedSource, entry: Any) -> dict[str, Any]:
    link = entry.get("link") or entry.get("id")
    return {
        "source": source.id,
        "source_name": source.name,
        "feed_url": source.rss_url,
        "url": link,
        "id": entry.get("id"),
        "title": entry.get("title"),
        "description": strip_html(entry.get("summary") or entry.get("description")),
        "published_at": parse_feed_datetime(
            entry.get("published_parsed") or entry.get("updated_parsed") or entry.get("published")
        ),
        "authors": parse_authors(entry),
        "tags": [tag.get("term") for tag in entry.get("tags", []) if tag.get("term")],
    }


def parse_authors(entry: Any) -> list[str]:
    authors = []
    for author in entry.get("authors", []):
        name = author.get("name")
        if name:
            authors.append(name)

    fallback = entry.get("author")
    if fallback and fallback not in authors:
        authors.append(fallback)
    return authors


def parse_feed_datetime(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, struct_time):
        return datetime(*value[:6], tzinfo=timezone.utc).isoformat()
    if isinstance(value, str):
        try:
            return parsedate_to_datetime(value).isoformat()
        except (TypeError, ValueError, IndexError, AttributeError):
            return value
    return None


def strip_html(value: str | None) -> str | None:
    if not value:
        return None

    try:
        from bs4 import BeautifulSoup

        return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    except Exception:
        return " ".join(value.split())

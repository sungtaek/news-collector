from __future__ import annotations

import json
from pathlib import Path

from news_collector.models import FeedSource


DEFAULT_FEEDS_PATH = Path(__file__).resolve().parents[2] / "config" / "feeds.json"


def load_feed_sources(path: Path = DEFAULT_FEEDS_PATH) -> list[FeedSource]:
    with path.open("r", encoding="utf-8") as file:
        raw_sources = json.load(file)

    sources: list[FeedSource] = []
    for raw_source in raw_sources:
        sources.append(
            FeedSource(
                id=raw_source["id"],
                name=raw_source["name"],
                rss_url=raw_source["rss_url"],
            )
        )
    return sources

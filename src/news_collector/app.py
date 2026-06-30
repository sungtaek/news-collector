from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from news_collector.fetcher import ArticleFetcher
from news_collector.metadata import build_record
from news_collector.models import ArticleRecord, CollectionResult, FeedSource
from news_collector.rss import iter_feed_entries


KST = ZoneInfo("Asia/Seoul")


class NewsCollector:
    def __init__(self, sources: list[FeedSource], fetcher: ArticleFetcher | None = None) -> None:
        self.sources = sources
        self.fetcher = fetcher or ArticleFetcher()

    def collect(self, limit_per_feed: int | None = None, skip_fetch: bool = False) -> CollectionResult:
        started_at = datetime.now(tz=KST)
        records: list[ArticleRecord] = []

        for rss_entry in iter_feed_entries(self.sources, limit_per_feed=limit_per_feed):
            if not rss_entry.get("url"):
                continue

            if skip_fetch:
                records.append(build_record(rss_entry, fetched=None, fetch_status="skipped"))
                continue

            try:
                fetched = self.fetcher.fetch(rss_entry["url"])
            except Exception as exc:
                records.append(
                    build_record(
                        rss_entry,
                        fetched=None,
                        fetch_status="failed",
                        fetch_error=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue

            fetch_status = "ok" if fetched.text else "partial"
            records.append(build_record(rss_entry, fetched=fetched, fetch_status=fetch_status))

        finished_at = datetime.now(tz=KST)
        return CollectionResult(records=records, started_at=started_at, finished_at=finished_at)

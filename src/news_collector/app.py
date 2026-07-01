from __future__ import annotations

from datetime import datetime
import logging
from zoneinfo import ZoneInfo

from news_collector.fetcher import ArticleFetcher
from news_collector.metadata import build_record
from news_collector.models import ArticleRecord, CollectionResult, FeedSource
from news_collector.rss import iter_feed_entries


KST = ZoneInfo("Asia/Seoul")
logger = logging.getLogger(__name__)


class NewsCollector:
    def __init__(self, sources: list[FeedSource], fetcher: ArticleFetcher | None = None) -> None:
        self.sources = sources
        self.fetcher = fetcher or ArticleFetcher()

    def collect(self, limit_per_feed: int | None = None, skip_fetch: bool = False, summary_method: str = "extractive", summary_max_chars: int | None = None) -> CollectionResult:
        started_at = datetime.now(tz=KST)
        records: list[ArticleRecord] = []
        logger.info("collection start sources=%d limit_per_feed=%s skip_fetch=%s summary_method=%s summary_max_chars=%s", len(self.sources), limit_per_feed, skip_fetch, summary_method, summary_max_chars)

        for rss_entry in iter_feed_entries(self.sources, limit_per_feed=limit_per_feed):
            if not rss_entry.get("url"):
                logger.warning("rss entry skipped source=%s reason=missing_url title=%r", rss_entry.get("source"), rss_entry.get("title"))
                continue

            logger.info("article process start source=%s title=%r url=%s", rss_entry.get("source"), rss_entry.get("title"), rss_entry["url"])
            if skip_fetch:
                records.append(build_record(rss_entry, fetched=None, fetch_status="skipped", summary_method=summary_method, summary_max_chars=summary_max_chars))
                logger.info("article process skipped url=%s", rss_entry["url"])
                continue

            try:
                fetched = self.fetcher.fetch(rss_entry["url"])
            except Exception as exc:
                logger.exception("article fetch failed url=%s", rss_entry["url"])
                records.append(
                    build_record(
                        rss_entry,
                        fetched=None,
                        fetch_status="failed",
                        fetch_error=f"{type(exc).__name__}: {exc}",
                        summary_method=summary_method,
                        summary_max_chars=summary_max_chars,
                    )
                )
                continue

            fetch_status = "ok" if fetched.text else "partial"
            logger.info("article process done status=%s text_chars=%d url=%s", fetch_status, len(fetched.text or ""), rss_entry["url"])
            records.append(build_record(rss_entry, fetched=fetched, fetch_status=fetch_status, summary_method=summary_method, summary_max_chars=summary_max_chars))

        finished_at = datetime.now(tz=KST)
        logger.info("collection done records=%d ok=%d failed=%d", len(records), sum(1 for record in records if record.fetch_status == "ok"), sum(1 for record in records if record.fetch_status == "failed"))
        return CollectionResult(records=records, started_at=started_at, finished_at=finished_at)

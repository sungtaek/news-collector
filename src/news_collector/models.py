from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class FeedSource:
    id: str
    name: str
    rss_url: str


@dataclass
class ArticleRecord:
    source: str
    source_name: str
    url: str
    title: str | None = None
    published_at: str | None = None
    modified_at: str | None = None
    authors: list[str] = field(default_factory=list)
    language: str | None = None
    description: str | None = None
    summary: str | None = None
    text: str | None = None
    image_url: str | None = None
    top_image_url: str | None = None
    keywords: list[str] = field(default_factory=list)
    fetched_at: str | None = None
    fetch_status: str = "pending"
    fetch_error: str | None = None
    rss: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CollectionResult:
    records: list[ArticleRecord]
    started_at: datetime
    finished_at: datetime

    @property
    def ok_count(self) -> int:
        return sum(1 for record in self.records if record.fetch_status == "ok")

    @property
    def failed_count(self) -> int:
        return sum(1 for record in self.records if record.fetch_status == "failed")

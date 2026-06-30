from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from news_collector.fetcher import FetchedArticle
from news_collector.models import ArticleRecord


KST = ZoneInfo("Asia/Seoul")


def build_record(
    rss_entry: dict,
    fetched: FetchedArticle | None,
    fetch_status: str,
    fetch_error: str | None = None,
) -> ArticleRecord:
    now = datetime.now(tz=KST).isoformat(timespec="seconds")
    source = rss_entry["source"]
    source_name = rss_entry["source_name"]
    url = rss_entry["url"]

    title = first_non_empty(
        getattr(fetched, "title", None) if fetched else None,
        rss_entry.get("title"),
    )
    text = normalize_text(getattr(fetched, "text", None) if fetched else None)
    description = first_non_empty(
        getattr(fetched, "description", None) if fetched else None,
        rss_entry.get("description"),
        make_extractive_description(text),
    )
    authors = merge_unique(
        getattr(fetched, "authors", None) if fetched else None,
        rss_entry.get("authors"),
    )
    keywords = merge_unique(
        getattr(fetched, "keywords", None) if fetched else None,
        rss_entry.get("tags"),
    )

    return ArticleRecord(
        source=source,
        source_name=source_name,
        url=url,
        title=title,
        published_at=to_isoformat(getattr(fetched, "date_publish", None) if fetched else None)
        or rss_entry.get("published_at"),
        modified_at=to_isoformat(getattr(fetched, "date_modify", None) if fetched else None),
        authors=authors,
        language=getattr(fetched, "language", None) if fetched else None,
        description=description,
        text=text,
        image_url=getattr(fetched, "image_url", None) if fetched else None,
        top_image_url=getattr(fetched, "main_image", None) if fetched else None,
        keywords=keywords,
        fetched_at=now,
        fetch_status=fetch_status,
        fetch_error=fetch_error,
        rss=rss_entry,
    )


def first_non_empty(*values: str | None) -> str | None:
    for value in values:
        if value and value.strip():
            return value.strip()
    return None


def merge_unique(*value_groups: list[str] | None) -> list[str]:
    seen = set()
    merged = []
    for values in value_groups:
        for value in values or []:
            normalized = value.strip()
            if normalized and normalized not in seen:
                seen.add(normalized)
                merged.append(normalized)
    return merged


def normalize_text(value: str | None) -> str | None:
    if not value:
        return None
    return "\n".join(line.strip() for line in value.splitlines() if line.strip())


def make_extractive_description(text: str | None, max_chars: int = 300) -> str | None:
    if not text:
        return None
    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 1].rstrip() + "..."


def to_isoformat(value: object | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)

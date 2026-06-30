from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from news_collector.models import ArticleRecord


def write_jsonl(records: Iterable[ArticleRecord], output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output_path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
            count += 1
    return count

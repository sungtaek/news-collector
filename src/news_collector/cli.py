from __future__ import annotations

import argparse
from pathlib import Path

from news_collector.app import NewsCollector
from news_collector.config import DEFAULT_FEEDS_PATH, load_feed_sources
from news_collector.storage import write_jsonl


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "collect":
        return run_collect(args)

    parser.print_help()
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="news-collector")
    subparsers = parser.add_subparsers(dest="command")

    collect = subparsers.add_parser("collect", help="Collect RSS entries and article metadata.")
    collect.add_argument(
        "--feeds",
        type=Path,
        default=DEFAULT_FEEDS_PATH,
        help="Path to RSS feed configuration JSON.",
    )
    collect.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of RSS entries to process per feed.",
    )
    collect.add_argument(
        "--output",
        type=Path,
        default=Path("data/articles.jsonl"),
        help="JSONL output path.",
    )
    collect.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Parse RSS and build records without fetching article pages.",
    )
    return parser


def run_collect(args: argparse.Namespace) -> int:
    sources = load_feed_sources(args.feeds)
    collector = NewsCollector(sources=sources)
    result = collector.collect(limit_per_feed=args.limit, skip_fetch=args.skip_fetch)
    count = write_jsonl(result.records, args.output)

    print(
        "collection finished: "
        f"records={count}, ok={result.ok_count}, failed={result.failed_count}, "
        f"output={args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

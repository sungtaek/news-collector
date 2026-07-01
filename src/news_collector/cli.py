from __future__ import annotations

import argparse
import logging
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
    collect.add_argument(
        "--summary-method",
        choices=["none", "extractive", "llm"],
        default="extractive",
        help="Summary generation method. llm is reserved for the next implementation step.",
    )
    collect.add_argument(
        "--summary-max-chars",
        type=int,
        default=None,
        help="Maximum summary length in characters. Keeps whole summary sentences when possible.",
    )
    collect.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging verbosity.",
    )
    return parser


def run_collect(args: argparse.Namespace) -> int:
    configure_logging(args.log_level)
    sources = load_feed_sources(args.feeds)
    if args.summary_method == "llm":
        raise SystemExit("LLM summary is not implemented yet. Use --summary-method extractive or none.")
    collector = NewsCollector(sources=sources)
    result = collector.collect(
        limit_per_feed=args.limit,
        skip_fetch=args.skip_fetch,
        summary_method=args.summary_method,
        summary_max_chars=args.summary_max_chars,
    )
    count = write_jsonl(result.records, args.output)

    print(
        "collection finished: "
        f"records={count}, ok={result.ok_count}, failed={result.failed_count}, "
        f"output={args.output}"
    )
    return 0


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

from dataclasses import dataclass
import logging


MIN_EXTRACTED_TEXT_LENGTH = 300
MIN_EXTRACTED_PARAGRAPHS = 2
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
logger = logging.getLogger(__name__)

@dataclass
class FetchedArticle:
    url: str
    title: str | None = None
    text: str | None = None
    authors: list[str] | None = None
    date_publish: object | None = None
    date_modify: object | None = None
    description: str | None = None
    language: str | None = None
    image_url: str | None = None
    main_image: str | None = None
    keywords: list[str] | None = None


class ArticleFetcher:
    def fetch(self, url: str) -> FetchedArticle:
        logger.info("html fetch start method=requests url=%s", url)
        html_source = fetch_html_with_requests(url)
        logger.info("html fetch done method=requests html_chars=%d url=%s", len(html_source or ""), url)
        title: str | None = None
        text: str | None = None

        if html_source:
            logger.info("extract start extractor=trafilatura source=requests url=%s", url)
            extracted = extract_with_trafilatura(html_source, url=url)
            title = extracted.title
            text = extracted.text
            logger.info("extract done extractor=trafilatura source=requests text_chars=%d url=%s", len(text or ""), url)

            if is_failed_extraction(text):
                logger.info("extract fallback reason=short_text threshold_chars=%d threshold_paragraphs=%d extractor=readability text_chars=%d paragraphs=%d url=%s", MIN_EXTRACTED_TEXT_LENGTH, MIN_EXTRACTED_PARAGRAPHS, len(text or ""), count_paragraphs(text), url)
                extracted = extract_with_readability(html_source)
                title = first_non_empty(title, extracted.title)
                text = extracted.text
                logger.info("extract done extractor=readability source=requests text_chars=%d url=%s", len(text or ""), url)

        if is_failed_extraction(text):
            logger.info("html fetch fallback reason=short_text threshold_chars=%d threshold_paragraphs=%d method=playwright text_chars=%d paragraphs=%d url=%s", MIN_EXTRACTED_TEXT_LENGTH, MIN_EXTRACTED_PARAGRAPHS, len(text or ""), count_paragraphs(text), url)
            playwright_html = fetch_html_with_playwright(url)
            logger.info("html fetch done method=playwright html_chars=%d url=%s", len(playwright_html or ""), url)
            if playwright_html:
                logger.info("extract start extractor=trafilatura source=playwright url=%s", url)
                extracted = extract_with_trafilatura(playwright_html, url=url)
                title = first_non_empty(title, extracted.title)
                text = extracted.text
                logger.info("extract done extractor=trafilatura source=playwright text_chars=%d url=%s", len(text or ""), url)

        return FetchedArticle(url=url, title=title, text=text)


@dataclass(frozen=True)
class ExtractedContent:
    text: str | None = None
    title: str | None = None


def fetch_html_with_requests(url: str) -> str | None:
    try:
        import requests
    except ImportError as exc:
        raise RuntimeError("requests is not installed. Install dependencies with `python -m pip install -e .`.") from exc

    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.text
    except requests.RequestException as exc:
        logger.warning("html fetch failed method=requests error=%s url=%s", exc, url)
        return None


def fetch_html_with_playwright(url: str) -> str | None:
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning("html fetch skipped method=playwright reason=not_installed url=%s", url)
        return None

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(user_agent=USER_AGENT)
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=REQUEST_TIMEOUT_SECONDS * 1000)
                except PlaywrightTimeoutError as exc:
                    logger.warning("html fetch timed out method=playwright stage=goto returning_partial_content error=%s url=%s", exc, url)
                return page.content()
            finally:
                browser.close()
    except PlaywrightError as exc:
        logger.warning("html fetch failed method=playwright error=%s url=%s", exc, url)
        return None


def extract_with_trafilatura(html_source: str, url: str | None = None) -> ExtractedContent:
    try:
        import trafilatura
    except ImportError as exc:
        raise RuntimeError("trafilatura is not installed. Install dependencies with `python -m pip install -e .`.") from exc

    text = trafilatura.extract(html_source, url=url, include_comments=False, include_tables=False, favor_precision=True)
    title = None

    try:
        metadata = trafilatura.extract_metadata(html_source, default_url=url)
        title = getattr(metadata, "title", None) if metadata else None
    except Exception as exc:
        logger.debug("metadata extraction failed extractor=trafilatura error=%s", exc)
        title = None

    return ExtractedContent(text=normalize_text(text), title=normalize_text(title))


def extract_with_readability(html_source: str) -> ExtractedContent:
    try:
        from bs4 import BeautifulSoup
        from readability import Document
    except ImportError as exc:
        raise RuntimeError("readability-lxml and beautifulsoup4 are not installed. Install dependencies with `python -m pip install -e .`.") from exc

    try:
        document = Document(html_source)
        summary_html = document.summary(html_partial=True)
        text = BeautifulSoup(summary_html, "html.parser").get_text("\n", strip=True)
        return ExtractedContent(text=normalize_text(text), title=normalize_text(document.short_title()))
    except Exception as exc:
        logger.warning("extract failed extractor=readability error=%s", exc)
        return ExtractedContent()


def is_failed_extraction(text: str | None) -> bool:
    normalized = normalize_text(text)
    if not normalized:
        return True
    return len(normalized) < MIN_EXTRACTED_TEXT_LENGTH or count_paragraphs(normalized) < MIN_EXTRACTED_PARAGRAPHS


def count_paragraphs(text: str | None) -> int:
    normalized = normalize_text(text)
    if not normalized:
        return 0
    return len([line for line in normalized.splitlines() if line.strip()])


def first_non_empty(*values: str | None) -> str | None:
    for value in values:
        if value and value.strip():
            return value.strip()
    return None


def normalize_text(value: str | None) -> str | None:
    if not value:
        return None
    normalized = "\n".join(line.strip() for line in value.splitlines() if line.strip())
    return normalized or None

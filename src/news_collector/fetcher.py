from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from urllib.request import Request, urlopen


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
        try:
            from newsplease import NewsPlease
        except ImportError as exc:
            raise RuntimeError(
                "news-please is not installed. Install dependencies with `python -m pip install -e .`."
            ) from exc

        ensure_nltk_tokenizers()
        article = NewsPlease.from_url(url)
        text = first_non_empty(
            getattr(article, "maintext", None),
            getattr(article, "text", None),
        )
        if not text and "chosun.com" in url:
            text = extract_chosun_text(url)

        return FetchedArticle(
            url=url,
            title=getattr(article, "title", None),
            text=text,
            authors=list(getattr(article, "authors", None) or []),
            date_publish=getattr(article, "date_publish", None),
            date_modify=getattr(article, "date_modify", None),
            description=getattr(article, "description", None),
            language=getattr(article, "language", None),
            image_url=getattr(article, "image_url", None),
            main_image=getattr(article, "main_image", None),
            keywords=list(getattr(article, "keywords", None) or []),
        )


def ensure_nltk_tokenizers() -> None:
    try:
        import nltk
    except ImportError:
        return

    for package, resource in (
        ("punkt", "tokenizers/punkt"),
        ("punkt_tab", "tokenizers/punkt_tab"),
    ):
        try:
            nltk.data.find(resource)
        except LookupError:
            nltk.download(package, quiet=True)


def first_non_empty(*values: str | None) -> str | None:
    for value in values:
        if value and value.strip():
            return value.strip()
    return None


def extract_chosun_text(url: str) -> str | None:
    html_source = fetch_html(url)
    if not html_source:
        return None

    marker = "Fusion.globalContent="
    start = html_source.find(marker)
    if start < 0:
        return None

    json_start = html_source.find("{", start + len(marker))
    if json_start < 0:
        return None

    json_text = extract_balanced_json_object(html_source, json_start)
    if not json_text:
        return None

    try:
        content = json.loads(json_text)
    except json.JSONDecodeError:
        return None

    paragraphs: list[str] = []
    collect_arc_text(content.get("content_elements", []), paragraphs)
    return "\n".join(paragraphs) or None


def fetch_html(url: str) -> str | None:
    request = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
            )
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except Exception:
        return None


def extract_balanced_json_object(source: str, start: int) -> str | None:
    depth = 0
    in_string = False
    escape = False

    for index in range(start, len(source)):
        char = source[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == "\"":
                in_string = False
            continue

        if char == "\"":
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]

    return None


def collect_arc_text(elements: list[dict], paragraphs: list[str]) -> None:
    for element in elements:
        element_type = element.get("type")
        if element_type == "text":
            text = clean_html_text(element.get("content"))
            if text:
                paragraphs.append(text)
        elif element_type in {"list", "quote"}:
            collect_arc_text(element.get("items", []), paragraphs)
        elif isinstance(element.get("content_elements"), list):
            collect_arc_text(element["content_elements"], paragraphs)


def clean_html_text(value: str | None) -> str | None:
    if not value:
        return None
    try:
        from bs4 import BeautifulSoup

        text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", value)
    return " ".join(html.unescape(text).split()) or None

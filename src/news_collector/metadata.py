from __future__ import annotations

from datetime import datetime
import re
import logging
import os
import warnings
from zoneinfo import ZoneInfo

from news_collector.fetcher import FetchedArticle
from news_collector.models import ArticleRecord


KST = ZoneInfo("Asia/Seoul")
logger = logging.getLogger(__name__)
KSS_SUMMARY_BACKENDS = ("fast", "punct")
warnings.filterwarnings("ignore", message="overflow encountered in scalar add", category=RuntimeWarning, module=r"pecab\._tokenizer")
DEFAULT_LLM_MODEL = "gpt-5.4-mini"
DEFAULT_LLM_TIMEOUT_SECONDS = 30
DEFAULT_LLM_INPUT_MAX_CHARS = 12000
DEFAULT_LLM_MAX_TOKENS = 256
DEFAULT_LOCAL_LLM_API_KEY = "local"


def build_record(
    rss_entry: dict,
    fetched: FetchedArticle | None,
    fetch_status: str,
    fetch_error: str | None = None,
    summary_method: str = "extractive",
    summary_max_chars: int | None = None,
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
    summary = make_summary(text, method=summary_method, max_chars=summary_max_chars, title=title)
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
        summary=summary,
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

SUMMARY_PARAGRAPH_COUNT = 3
SUMMARY_MIN_PARAGRAPHS = 2
SUMMARY_TOKEN_PATTERN = re.compile(r"[0-9A-Za-z가-힣]{2,}")
SUMMARY_ALLOWED_CHARS_PATTERN = re.compile(r"[^0-9A-Za-z가-힣 .,!?;:\-()\[\]\n]")
QUOTE_PREFIX_PATTERN = re.compile(r"^\[[^\]]{1,40}[:：]")
BOILERPLATE_SUMMARY_PATTERNS = (
    "영상취재", "영상편집", "제보는", "저작권자", "무단 전재", "AI 학습",
    "전체 내용을 이해하기 위해서는", "이미지 확대", "기자입니다", "특파원입니다",
)
SIMILAR_SENTENCE_THRESHOLD = 0.82

SUMMARY_STOPWORDS = {
    "그리고", "그러나", "하지만", "또한", "관련", "이번", "지난", "있는", "없는",
    "했다", "한다", "있다", "없다", "된다", "대한", "위해", "통해", "대해",
}


def make_summary(text: str | None, method: str = "extractive", max_chars: int | None = None, title: str | None = None) -> str | None:
    if method == "none":
        return None
    if method == "extractive":
        return make_extractive_summary(text, max_chars=max_chars, title=title)
    if method == "llm":
        return make_llm_summary(text, max_chars=max_chars, title=title)
    raise ValueError(f"Unsupported summary method: {method}")


def make_llm_summary(text: str | None, max_chars: int | None = None, title: str | None = None) -> str | None:
    cleaned = clean_summary_text(text)
    if not cleaned:
        return None

    base_url = os.environ.get("NEWS_COLLECTOR_LLM_BASE_URL")
    api_key = os.environ.get("NEWS_COLLECTOR_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        if base_url:
            api_key = DEFAULT_LOCAL_LLM_API_KEY
        else:
            raise RuntimeError("OPENAI_API_KEY is required for --summary-method llm.")

    try:
        from openai import OpenAI, OpenAIError
    except ImportError as exc:
        raise RuntimeError("The openai package is required for --summary-method llm. Install project dependencies again.") from exc

    model = os.environ.get("NEWS_COLLECTOR_LLM_MODEL", DEFAULT_LLM_MODEL)
    timeout = parse_positive_int_env("NEWS_COLLECTOR_LLM_TIMEOUT_SECONDS", DEFAULT_LLM_TIMEOUT_SECONDS)
    input_max_chars = parse_positive_int_env("NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS", DEFAULT_LLM_INPUT_MAX_CHARS)
    max_tokens = parse_positive_int_env("NEWS_COLLECTOR_LLM_MAX_TOKENS", DEFAULT_LLM_MAX_TOKENS)
    prompt_text = truncate_llm_input(cleaned, input_max_chars)
    target_chars = max_chars if max_chars and max_chars > 0 else 500
    user_prompt = build_llm_summary_prompt(
        prompt_text,
        title=title,
        target_chars=target_chars,
    )

    client_kwargs = {"api_key": api_key, "timeout": timeout}
    if base_url:
        client_kwargs["base_url"] = base_url
    client = OpenAI(**client_kwargs)
    request_kwargs = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "당신은 한국어 뉴스 요약기입니다. "
                    "반드시 존댓말의 자연스러운 한국어 문장으로만 답하세요. "
                    "목록, 제목, 따옴표, 설명, 추론 과정은 출력하지 마세요. "
                    "고유명사, 약어, 단위가 아닌 영어 단어를 섞지 마세요."
                ),
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    extra_body = build_llm_extra_body(base_url)
    if extra_body:
        request_kwargs["extra_body"] = extra_body
    try:
        response = client.chat.completions.create(**request_kwargs)
    except OpenAIError as exc:
        raise RuntimeError(f"LLM summary request failed error={exc}") from exc

    try:
        summary = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise RuntimeError("LLM summary response did not contain choices[0].message.content.") from exc

    return fit_summary_to_max_chars(summary, max_chars, title=title)


def build_llm_extra_body(base_url: str | None) -> dict | None:
    if not base_url:
        return None
    return {
        "chat_template_kwargs": {
            "enable_thinking": False,
        }
    }


def build_llm_summary_prompt(prompt_text: str, title: str | None, target_chars: int) -> str:
    return (
        f"제목: {title or '제목 없음'}\n"
        f"요약 길이: {target_chars}자 이내\n"
        "아래는 기사 원문입니다.\n"
        "원문에서 확인되는 핵심 사실만 사용해 2~3문장으로 요약하세요.\n"
        "반드시 존댓말을 사용하세요.\n"
        "원문에 없는 사실을 추가하지 마세요.\n"
        "고유명사, 약어, 단위가 아닌 영어 단어를 사용하지 마세요.\n"
        "추론 과정이나 설명을 출력하지 말고 최종 요약만 출력하세요.\n\n"
        f"{prompt_text}"
    )


def parse_positive_int_env(name: str, default: int) -> int:
    raw_value = os.environ.get(name)
    if not raw_value:
        return default
    try:
        value = int(raw_value)
    except ValueError:
        logger.warning("invalid integer env=%s value=%r default=%d", name, raw_value, default)
        return default
    if value <= 0:
        logger.warning("non-positive integer env=%s value=%r default=%d", name, raw_value, default)
        return default
    return value


def truncate_llm_input(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip()


def make_extractive_summary(text: str | None, max_paragraphs: int = SUMMARY_PARAGRAPH_COUNT, max_chars: int | None = None, title: str | None = None) -> str | None:
    candidate_count = max(max_paragraphs, 5) if max_chars else max_paragraphs
    kss_summary = make_kss_extractive_summary(text, max_sentences=candidate_count, max_chars=max_chars, title=title)
    if kss_summary:
        return kss_summary
    cleaned = clean_summary_text(text)
    paragraphs = split_summary_paragraphs(cleaned)
    paragraphs = filter_summary_candidates(paragraphs, title=title)
    if not paragraphs:
        return None
    if len(paragraphs) <= SUMMARY_MIN_PARAGRAPHS:
        return fit_summary_to_max_chars("\n".join(paragraphs), max_chars, title=title)

    frequencies = build_token_frequencies(paragraphs)
    if not frequencies:
        return fit_summary_to_max_chars("\n".join(paragraphs[:candidate_count]), max_chars, title=title)

    ranked = sorted(
        enumerate(paragraphs),
        key=lambda item: score_paragraph(item[1], frequencies),
        reverse=True,
    )
    selected_indexes = sorted(index for index, _ in ranked[:max_paragraphs])
    return fit_summary_to_max_chars("\n".join(paragraphs[index] for index in selected_indexes), max_chars, title=title)


def make_kss_extractive_summary(text: str | None, max_sentences: int = SUMMARY_PARAGRAPH_COUNT, max_chars: int | None = None, title: str | None = None) -> str | None:
    cleaned = clean_summary_text(text)
    if not cleaned:
        return None

    try:
        from kss import Kss
    except ImportError:
        return None

    try:
        clean_news = Kss("clean_news")
        summarize_sentences = Kss("summarize_sentences")
        cleaned_news = clean_news(cleaned, min_sentences=3, num_workers=1, verbose=False)
        cleaned_news = clean_summary_text(cleaned_news)
        if not cleaned_news:
            return None

        sentences = None
        for backend in KSS_SUMMARY_BACKENDS:
            try:
                sentences = summarize_sentences(
                    cleaned_news,
                    backend=backend,
                    max_sentences=max_sentences,
                    num_workers=1,
                    strip=True,
                )
                break
            except Exception as exc:
                logger.warning("kss summarize failed backend=%s error=%s", backend, exc)
        if sentences is None:
            return None
    except Exception as exc:
        logger.warning("kss summary failed error=%s", exc)
        return None

    if isinstance(sentences, str):
        candidates = [sentences]
    else:
        candidates = list(sentences or [])

    selected = filter_summary_candidates(candidates, title=title)
    return fit_summary_to_max_chars("\n".join(selected), max_chars, title=title) or None


def filter_summary_candidates(candidates: list[str], title: str | None = None) -> list[str]:
    selected: list[str] = []
    selected_keys: set[str] = set()
    selected_tokens: list[set[str]] = []
    title_key = make_sentence_key(title or "")
    title_tokens = set(tokenize_summary_text(title or ""))

    for candidate in candidates:
        normalized = clean_summary_text(candidate)
        if not normalized or is_bad_summary_candidate(normalized):
            continue

        key = make_sentence_key(normalized)

        if not key or key in selected_keys:
            continue

        tokens = set(tokenize_summary_text(normalized))
        if is_title_like_candidate(key, tokens, title_key, title_tokens):
            continue
        if is_similar_to_selected(tokens, selected_tokens):
            continue

        selected.append(normalized)
        selected_keys.add(key)
        selected_tokens.append(tokens)

    return selected


def is_bad_summary_candidate(text: str) -> bool:
    normalized = text.strip()
    if len(normalized) < 12:
        return True
    if QUOTE_PREFIX_PATTERN.search(normalized):
        return True
    return any(pattern in normalized for pattern in BOILERPLATE_SUMMARY_PATTERNS)


def make_sentence_key(text: str) -> str:
    return "".join(re.findall(r"[0-9A-Za-z가-힣]+", text.lower()))


def is_title_like_candidate(candidate_key: str, candidate_tokens: set[str], title_key: str, title_tokens: set[str]) -> bool:
    if not title_key:
        return False
    if candidate_key == title_key:
        return True
    if candidate_key and (candidate_key in title_key or title_key in candidate_key):
        shorter = min(len(candidate_key), len(title_key))
        longer = max(len(candidate_key), len(title_key))
        if shorter >= 12 and shorter / longer >= 0.72:
            return True
    if len(candidate_tokens) < 4 or len(title_tokens) < 4:
        return False
    intersection = len(candidate_tokens & title_tokens)
    union = len(candidate_tokens | title_tokens)
    return bool(union and intersection / union >= 0.72)


def is_similar_to_selected(tokens: set[str], selected_tokens: list[set[str]]) -> bool:
    if not tokens:
        return False
    if len(tokens) < 5:
        return False
    for previous in selected_tokens:
        if not previous:
            continue
        if len(previous) < 5:
            continue
        intersection = len(tokens & previous)
        union = len(tokens | previous)
        if union and intersection / union >= SIMILAR_SENTENCE_THRESHOLD:
            return True
    return False


def fit_summary_to_max_chars(summary: str | None, max_chars: int | None, title: str | None = None) -> str | None:
    normalized = clean_summary_text(summary)
    if not normalized:
        return None
    candidates = filter_summary_candidates(split_summary_paragraphs(normalized), title=title)
    if candidates:
        normalized = "\n".join(candidates)
    if max_chars is None or max_chars <= 0 or len(normalized) <= max_chars:
        return normalized

    selected: list[str] = []
    current_length = 0
    for candidate in split_summary_paragraphs(normalized):
        candidate_length = len(candidate)
        separator_length = 1 if selected else 0
        if current_length + separator_length + candidate_length <= max_chars:
            selected.append(candidate)
            current_length += separator_length + candidate_length
            continue
        if selected:
            break
        return truncate_at_sentence_boundary(candidate, max_chars)

    return "\n".join(selected) or truncate_at_sentence_boundary(normalized, max_chars)


def truncate_at_sentence_boundary(text: str, max_chars: int) -> str | None:
    normalized = clean_summary_text(text)
    if not normalized:
        return None
    if len(normalized) <= max_chars:
        return normalized

    boundary = max(
        normalized.rfind(".", 0, max_chars + 1),
        normalized.rfind("?", 0, max_chars + 1),
        normalized.rfind("!", 0, max_chars + 1),
        normalized.rfind("다.", 0, max_chars + 1),
        normalized.rfind("요.", 0, max_chars + 1),
    )
    if boundary >= max(20, max_chars // 2):
        if normalized[boundary : boundary + 2] in {"다.", "요."}:
            return normalized[: boundary + 2].strip()
        return normalized[: boundary + 1].strip()

    suffix = "..."
    if max_chars <= len(suffix):
        return normalized[:max_chars]
    return normalized[: max_chars - len(suffix)].rstrip() + suffix


def clean_summary_text(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = SUMMARY_ALLOWED_CHARS_PATTERN.sub(" ", text)
    return "\n".join(" ".join(line.split()) for line in cleaned.splitlines() if line.strip()) or None


def split_summary_paragraphs(text: str | None) -> list[str]:
    if not text:
        return []
    return [paragraph for paragraph in text.splitlines() if paragraph.strip()]


def build_token_frequencies(paragraphs: list[str]) -> dict[str, int]:
    frequencies: dict[str, int] = {}
    for paragraph in paragraphs:
        for token in tokenize_summary_text(paragraph):
            frequencies[token] = frequencies.get(token, 0) + 1
    return frequencies


def tokenize_summary_text(text: str) -> list[str]:
    tokens = [token.lower() for token in SUMMARY_TOKEN_PATTERN.findall(text)]
    return [token for token in tokens if token not in SUMMARY_STOPWORDS]


def score_paragraph(paragraph: str, frequencies: dict[str, int]) -> float:
    tokens = tokenize_summary_text(paragraph)
    if not tokens:
        return False
    if len(tokens) < 5:
        return 0.0
    score = sum(frequencies.get(token, 0) for token in tokens) / len(tokens)
    length_penalty = max(1.0, len(paragraph) / 600)
    return score / length_penalty

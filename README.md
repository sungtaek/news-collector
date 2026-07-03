# news-collector

국내 언론사 RSS 피드를 읽고, 기사 원문을 `requests`, `trafilatura`, `readability`, `Playwright`로 fetch/extract한 뒤 구조화된 메타데이터를 JSONL로 저장하는 Python 애플리케이션입니다.

현재 범위:

- `feedparser` 기반 RSS 수집
- `requests`/`Playwright` 기반 HTML fetch
- `trafilatura`/`readability` 기반 기사 본문 추출
- RSS/원문 기반 메타데이터 생성
- KSS 기반 추출식 요약 생성
- OpenAI Chat Completions 기반 LLM 요약 생성
- JSONL 파일 저장

아직 포함하지 않은 범위:

- DB 적재
- 스케줄러/워크플로 엔진

## 설치

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## Playwright 브라우저

동적 렌더링이 필요한 기사 페이지는 Playwright로 HTML을 다시 가져옵니다. 설치 후 한 번 브라우저를 설치하세요.

```bash
python -m playwright install chromium
```

## 실행

기본 RSS 목록으로 언론사별 최신 기사 5개씩 처리합니다.

```bash
news-collector collect --limit 5 --output data/articles.jsonl
```

Python 모듈로 직접 실행할 수도 있습니다.

```bash
python -m news_collector.cli collect --limit 5 --output data/articles.jsonl
```

요약 생성 방식은 `--summary-method`로 선택합니다. `extractive`, `llm`, `none`을 사용할 수 있습니다.

```bash
news-collector collect --limit 5 --summary-method extractive --summary-max-chars 200 --output data/articles.jsonl
```

LLM 요약은 OpenAI Python SDK로 Chat Completions API를 호출합니다.

```bash
export OPENAI_API_KEY="..."
news-collector collect --limit 5 --summary-method llm --summary-max-chars 300 --output data/articles.jsonl
```

환경변수로 모델과 요청 제한을 조정할 수 있습니다.

- `NEWS_COLLECTOR_LLM_MODEL`: 기본값 `gpt-5.4-mini`
- `NEWS_COLLECTOR_LLM_TIMEOUT_SECONDS`: 기본값 `30`
- `NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS`: 기본값 `12000`

네트워크 fetch 없이 RSS 파싱과 메타데이터 생성 흐름만 확인하려면:

```bash
news-collector collect --limit 3 --skip-fetch --output data/rss-only.jsonl
```

## RSS 설정

기본 설정은 [config/feeds.json](config/feeds.json)에 있습니다. RSS URL은 언론사 정책에 따라 바뀔 수 있으므로 운영 전에 실제 접근 여부를 확인하고 조정하세요.

## 출력 예시

각 줄은 하나의 기사 JSON 객체입니다.

```json
{
  "source": "kbs",
  "source_name": "KBS",
  "url": "https://...",
  "title": "기사 제목",
  "published_at": "2026-07-01T09:00:00+09:00",
  "authors": ["기자명"],
  "language": "ko",
  "description": "RSS 또는 원문 기반 짧은 설명",
  "summary": "추출식 또는 LLM 기반 요약",
  "text": "기사 본문",
  "keywords": [],
  "fetched_at": "2026-07-01T12:00:00+09:00",
  "fetch_status": "ok"
}
```

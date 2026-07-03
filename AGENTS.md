# news-collector 에이전트 지침

## 프로젝트 목표

`news-collector`는 국내 언론사 RSS 피드를 읽고, 기사 원문 페이지를 가져와 본문을 추출한 뒤, 메타데이터와 추출식 요약을 JSONL 파일로 저장하는 Python CLI 애플리케이션이다.

현재 구현 범위:

- 설정된 언론사 RSS 피드 읽기
- 기사 URL fetch
- 기사 본문 추출
- 정규화된 기사 메타데이터 생성
- 추출한 기사 본문 기반 요약 생성
- JSONL 파일 저장

아직 구현하지 않은 범위:

- DB 저장
- 스케줄링
- 워크플로 오케스트레이션
- LLM 기반 요약

## Fetch 및 본문 추출

기사 fetch와 본문 추출은 `src/news_collector/fetcher.py`가 담당한다.

현재 파이프라인:

1. `requests`로 URL을 fetch한다.
2. `trafilatura`로 기사 본문을 추출한다.
3. 추출 실패 시 `readability-lxml`로 다시 추출한다.
4. 그래도 실패하면 Playwright로 URL을 fetch한다.
5. Playwright HTML을 `trafilatura`로 추출한다.

추출 실패 기준:

- 정규화된 텍스트가 없음
- 텍스트 길이가 `MIN_EXTRACTED_TEXT_LENGTH = 300`보다 짧음
- 문단 수가 `MIN_EXTRACTED_PARAGRAPHS = 2`보다 적음

이 프로젝트는 기존 `news-please` 방식과 언론사별 fallback fetch 코드를 제거한 상태다. 명확한 새 요구가 없으면 다시 도입하지 않는다.

Playwright 설정:

- `wait_until="domcontentloaded"`
- `REQUEST_TIMEOUT_SECONDS = 20`
- `page.goto()` 타임아웃이 발생해도 가능한 경우 `page.content()`의 부분 HTML을 반환한다.

## 요약 생성

메타데이터 생성과 요약 생성은 `src/news_collector/metadata.py`가 담당한다.

요약은 RSS `description`이 아니라 정규화된 기사 `text` 필드에서 생성해야 한다.

CLI 옵션:

- `--summary-method none|extractive|llm`
- `--summary-max-chars N`

현재 동작:

- 기본 요약 방식은 `extractive`다.
- `none`은 요약 생성을 비활성화한다.
- `llm`은 예약 옵션이며 아직 구현하지 않았다. CLI에서 선택하면 명시적인 메시지와 함께 종료한다.
- `--summary-max-chars`는 가능한 경우 문장 또는 문단 경계를 보존하되, 필요하면 `...`를 붙여 지정 길이 안으로 자른다.

추출식 요약은 KSS를 사용할 수 있으면 우선 사용한다.

- `Kss("clean_news")`
- `Kss("summarize_sentences")`
- backend 순서: `("fast", "punct")`

KSS import 또는 요약이 실패하면 로컬 token-frequency 문단 scorer로 fallback한다.

요약 후보 정리에서 제거하거나 억제하는 항목:

- emoji 및 지원하지 않는 특수문자
- 인용/화자 표시 형태의 줄
- 영상 크레딧, 저작권 문구, 기자 서명, 기사 본문 안내 문구 등 boilerplate
- 완전 중복 후보
- 이미 선택된 후보와 매우 비슷한 문장
- 기사 제목과 매우 비슷한 후보

KSS/pecab 한국어 토큰화 과정에서 발생할 수 있는 `pecab._tokenizer` overflow runtime warning은 필터링한다.

## 로깅

CLI는 `--log-level DEBUG|INFO|WARNING|ERROR`를 지원한다.

현재 주요 로그:

- 수집 시작 및 완료
- RSS entry 처리 시작
- URL 누락 skip
- 기사 fetch 성공/실패
- `requests`에서 Playwright로 넘어가는 fetch fallback
- `trafilatura`, `readability`, Playwright HTML extraction 전환
- 텍스트 길이와 문단 수 기준 fallback 사유

## CLI 사용법

설치:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m playwright install chromium
```

console script 실행:

```bash
news-collector collect --limit 5 --summary-method extractive --summary-max-chars 200 --output data/articles.jsonl
```

module 실행:

```bash
python -m news_collector.cli collect --limit 5 --summary-method extractive --summary-max-chars 200 --output data/articles.jsonl
```

RSS-only dry run:

```bash
news-collector collect --limit 3 --skip-fetch --output data/rss-only.jsonl
```

## 프로젝트 구조

```text
config/feeds.json
README.md
pyproject.toml
src/news_collector/
  __init__.py
  app.py
  cli.py
  config.py
  fetcher.py
  metadata.py
  models.py
  rss.py
  storage.py
tests/
  test_fetcher.py
```

주요 모듈:

- `cli.py`: argparse CLI, logging setup, command dispatch
- `app.py`: RSS entry 수집 orchestration
- `rss.py`: feed parsing 및 normalized RSS entry 생성
- `fetcher.py`: article HTML fetch 및 기사 본문 추출
- `metadata.py`: record 생성, description fallback, summary 생성 및 filtering
- `models.py`: feed source, article record, collection result dataclass
- `storage.py`: JSONL output 작성
- `config.py`: feed config loading
- `tests/test_fetcher.py`: extraction quality와 summary behavior 회귀 테스트

## 의존성

`pyproject.toml`에 선언된 주요 의존성:

- `beautifulsoup4`
- `feedparser`
- `kss`
- `playwright`
- `readability-lxml`
- `requests`
- `trafilatura`

Python requirement: `>=3.11`

## 검증

변경 후 기본 검증 명령:

```bash
python3 -m compileall src tests
env PYTHONPATH=src python3 -m unittest discover -s tests
```

현재 확인된 테스트 결과:

```text
Ran 12 tests OK
```

## 다음 작업 후보

- 약한 요약 후보 필터링 개선: 짧은 방송 대본식 상황 설명 등
- `--summary-method llm` 구현
- LLM provider/config 형태 결정: API key, model, timeout, max output tokens 등
- JSONL 결과 품질 점검 도구 추가

## 작업 규칙

- 기존 모듈 경계를 우선 유지하고 변경 범위를 좁게 잡는다.
- 명확한 요구가 없으면 `news-please`를 다시 도입하지 않는다.
- 요약은 RSS `description`이 아니라 기사 `text`에서 생성해야 한다.
- dirty working tree가 있을 수 있으므로, 관련 없는 변경은 되돌리지 않는다.
- 코드/문서 확인에는 `rg`, `sed`를 우선 사용한다.

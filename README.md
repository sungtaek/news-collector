# news-collector

국내 언론사 RSS 피드를 읽고, 기사 원문을 `news-please`로 fetch한 뒤 구조화된 메타데이터를 JSONL로 저장하는 Python 애플리케이션입니다.

현재 범위:

- `feedparser` 기반 RSS 수집
- `news-please` 기반 기사 원문 fetch
- RSS/원문 기반 메타데이터 생성
- JSONL 파일 저장

아직 포함하지 않은 범위:

- DB 적재
- LLM/모델 기반 고급 요약
- 스케줄러/워크플로 엔진

## 설치

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

## NLTK 데이터

`news-please`는 내부적으로 NLTK tokenizer 데이터를 사용할 수 있습니다. 실행 중 `Resource punkt_tab not found` 오류가 나면 아래 명령으로 리소스를 내려받으세요.

```bash
python -m nltk.downloader punkt punkt_tab
```

애플리케이션도 실행 시 누락된 `punkt`, `punkt_tab` 다운로드를 한 번 시도합니다. 운영 환경에서는 배포 단계에서 미리 설치하는 편이 안정적입니다.

## 실행

기본 RSS 목록으로 언론사별 최신 기사 5개씩 처리합니다.

```bash
news-collector collect --limit 5 --output data/articles.jsonl
```

Python 모듈로 직접 실행할 수도 있습니다.

```bash
python -m news_collector.cli collect --limit 5 --output data/articles.jsonl
```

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
  "text": "기사 본문",
  "keywords": [],
  "fetched_at": "2026-07-01T12:00:00+09:00",
  "fetch_status": "ok"
}
```

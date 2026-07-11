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

LLM 요약은 기사 원문을 OpenAI Python SDK로 Chat Completions API에 전달해 존댓말 요약으로 생성합니다.

```bash
export OPENAI_API_KEY="..."
news-collector collect --limit 5 --summary-method llm --summary-max-chars 300 --output data/articles.jsonl
```

환경변수로 모델과 요청 제한을 조정할 수 있습니다.

- `NEWS_COLLECTOR_LLM_MODEL`: 기본값 `gpt-5.4-mini`
- `NEWS_COLLECTOR_LLM_BASE_URL`: OpenAI-compatible 서버 URL. 예: `http://127.0.0.1:8080/v1`
- `NEWS_COLLECTOR_LLM_API_KEY`: 선택. 로컬 서버에서는 생략 시 `local` 사용
- `NEWS_COLLECTOR_LLM_TIMEOUT_SECONDS`: 기본값 `30`
- `NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS`: 기본값 `12000`
- `NEWS_COLLECTOR_LLM_MAX_TOKENS`: 기본값 `256`

`NEWS_COLLECTOR_LLM_BASE_URL`을 설정한 로컬 OpenAI-compatible 서버에는 `extra_body.chat_template_kwargs.enable_thinking=false`를 함께 보내 추론 출력을 끕니다.

### llama.cpp sidecar

GPU 기반 로컬 요약을 시험하려면 llama.cpp 서버를 sidecar로 띄울 수 있습니다. 기본 모델은 `unsloth/Qwen3-4B-Instruct-2507-GGUF:UD-Q4_K_XL`입니다.

```bash
docker compose -f docker-compose.llama.yml up -d
```

서버가 뜬 뒤 로컬 OpenAI-compatible endpoint를 지정해서 실행합니다.

```bash
export NEWS_COLLECTOR_LLM_BASE_URL="http://127.0.0.1:8080/v1"
export NEWS_COLLECTOR_LLM_MODEL="unsloth/Qwen3-4B-Instruct-2507-GGUF:UD-Q4_K_XL"
export NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS=2500
export NEWS_COLLECTOR_LLM_MAX_TOKENS=160

news-collector collect --limit 5 --summary-method llm --summary-max-chars 300 --output data/articles-local-llm.jsonl
```

`docker-compose.llama.yml`에는 기본 `LLAMA_CPP_*` 값이 반영되어 있습니다.

- `LLAMA_CPP_IMAGE`: 기본값 `ghcr.io/ggml-org/llama.cpp:server-cuda`
- `LLAMA_CPP_PORT`: 호스트 포트. 기본값 `8080`
- `LLAMA_CPP_SERVER_PORT`: 컨테이너 내부 서버 포트. 기본값 `8080`
- `LLAMA_CPP_HOST`: 기본값 `0.0.0.0`
- `LLAMA_CPP_HF_MODEL`: 기본값 `unsloth/Qwen3-4B-Instruct-2507-GGUF:UD-Q4_K_XL`
- `LLAMA_CPP_CONTEXT_SIZE`: 기본값 `4096`
- `LLAMA_CPP_THREADS`: 기본값 `8`
- `LLAMA_CPP_N_GPU_LAYERS`: 기본값 `99`

다른 값으로 실행해야 할 때만 Compose 실행 전에 환경변수로 override합니다.

```bash
export LLAMA_CPP_THREADS=12
export LLAMA_CPP_CONTEXT_SIZE=8192
docker compose -f docker-compose.llama.yml up -d
```

CPU로만 실행해야 하면 CUDA 이미지와 GPU offload를 끕니다.

```bash
export LLAMA_CPP_IMAGE="ghcr.io/ggml-org/llama.cpp:server"
export LLAMA_CPP_N_GPU_LAYERS=0
docker compose -f docker-compose.llama.yml up -d
```

Qwen3 1.7B를 CPU로만 실행하려면 CPU 전용 Compose 파일을 사용합니다.

```bash
docker compose -f docker-compose.qwen-cpu.yml up -d
```

collector 실행:

```bash
export NEWS_COLLECTOR_LLM_BASE_URL="http://127.0.0.1:8080/v1"
export NEWS_COLLECTOR_LLM_MODEL="unsloth/Qwen3-1.7B-GGUF:Q4_K_M"
export NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS=4000
export NEWS_COLLECTOR_LLM_MAX_TOKENS=220

news-collector collect --limit 5 --summary-method llm --summary-max-chars 300 --output data/articles-qwen-1.7b-cpu.jsonl
```

### EXAONE CPU sidecar

한국어 요약 품질을 비교하려면 EXAONE 3.5 2.4B GGUF를 CPU로 띄울 수 있습니다. 기본 모델은 `LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF:Q4_K_M`입니다.

```bash
docker compose -f docker-compose.exaone-cpu.yml up -d
```

collector는 같은 OpenAI-compatible endpoint를 사용하되 모델명만 EXAONE으로 맞춥니다.

```bash
export NEWS_COLLECTOR_LLM_BASE_URL="http://127.0.0.1:8080/v1"
export NEWS_COLLECTOR_LLM_MODEL="LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct-GGUF:Q4_K_M"
export NEWS_COLLECTOR_LLM_INPUT_MAX_CHARS=4000
export NEWS_COLLECTOR_LLM_MAX_TOKENS=220

news-collector collect --limit 5 --summary-method llm --summary-max-chars 300 --output data/articles-exaone-cpu.jsonl
```

CPU 성능에 따라 thread 수와 컨텍스트 크기를 조정합니다.

```bash
export LLAMA_CPP_THREADS=8
export LLAMA_CPP_CONTEXT_SIZE=4096
docker compose -f docker-compose.exaone-cpu.yml up -d
```

EXAONE 3.5 모델은 `EXAONE AI Model License Agreement 1.1 - NC` 라이선스입니다. 연구/개인 비교에는 적합하지만 상업 사용은 라이선스를 먼저 확인하세요.

중지:

```bash
docker compose -f docker-compose.llama.yml down
docker compose -f docker-compose.qwen-cpu.yml down
docker compose -f docker-compose.exaone-cpu.yml down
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
  "summary": "추출식 또는 LLM 기반 요약",
  "text": "기사 본문",
  "keywords": [],
  "fetched_at": "2026-07-01T12:00:00+09:00",
  "fetch_status": "ok"
}
```

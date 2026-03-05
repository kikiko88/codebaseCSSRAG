# CBLA - CodeBase Log Analyzer 개발완료 보고서

> 작성일: 2026-01-28
> 버전: 1.0.0
> 목적: AI 어시스턴트가 이 문서를 읽고 CBLA 시스템을 빠르게 이해하기 위한 기술 문서

---

## 1. 시스템 개요

CBLA(CodeBase Log Analyzer)는 **WorkBot RPA 프로그램의 에러 로그를 LLM으로 분석**하는 CS 지원 시스템이다.
소스 코드 기반 RAG(Retrieval Augmented Generation)와 분석 이력 RAG를 활용하여 로그에 대한 정확한 원인 분석과 해결 방안을 제공한다.

### 핵심 기능
- 에러 로그 입력 -> LLM 기반 분석 결과 출력
- Code RAG: WorkBot C# 소스코드를 벡터DB에 인덱싱하여 관련 코드 참조
- History RAG: 과거 분석 이력에서 유사 케이스를 검색하여 일관된 분석 제공
- 분석 결과 피드백(해결여부, 유용성 평점) 관리

---

## 2. 기술 스택

| 구분 | 기술 | 상세 |
|------|------|------|
| Backend | Python 3.11+ / FastAPI | 비동기 웹 프레임워크 |
| LLM | Ollama / gemma3:12b | 로컬 LLM 서버 |
| Embedding | Ollama / nomic-embed-text | 768차원 벡터 |
| Vector DB | ChromaDB (PersistentClient) | 로컬 파일 저장 |
| Database | SQLite | 분석 이력, 빌드 로그 |
| Frontend | Vanilla HTML/CSS/JS | 단일 페이지 웹 UI |
| 배포 | 로컬 PC | 포트 8088 |

### 전제조건
- Ollama가 localhost:11434에서 실행 중이어야 함
- gemma3:12b 모델과 nomic-embed-text 모델이 Ollama에 설치되어 있어야 함
- WorkBot 소스코드가 `D:\EDENTNS\1. Workbot\2. Source\WorkBot` 경로에 존재해야 함

---

## 3. 프로젝트 구조

```
D:\EDENTNS\6. CS\cbla\
├── app/                           # 백엔드 애플리케이션
│   ├── __init__.py
│   ├── main.py                    # FastAPI 앱, 라우터 등록, 라이프사이클
│   ├── api/
│   │   ├── analyze.py             # POST /api/v1/analyze - 로그 분석 API
│   │   └── admin.py               # 관리 API (RAG 재빌드, 이력 관리 등)
│   ├── core/
│   │   ├── config.py              # YAML 설정 로더, 전역 config 객체
│   │   ├── logging.py             # loguru 로깅 설정
│   │   └── security.py            # IP 기반 접근 제어
│   ├── filters/
│   │   ├── input_filter.py        # 입력 검증 (길이, 민감정보 마스킹)
│   │   └── output_filter.py       # 출력 검증 (민감정보 제거)
│   ├── models/
│   │   └── schemas.py             # Pydantic 요청/응답 모델 정의
│   └── services/
│       ├── analyzer.py            # 메인 분석 서비스 (파이프라인 오케스트레이션)
│       ├── llm_service.py         # Ollama LLM/Embedding 호출
│       ├── code_rag_service.py    # Code RAG 검색 서비스
│       ├── code_rag_builder.py    # Code RAG 인덱스 빌드 (C# 파싱, 청킹)
│       ├── history_rag_service.py # History RAG 검색/저장
│       ├── code_sync.py           # 코드 소스 동기화 (Git/로컬)
│       ├── database.py            # SQLite CRUD
│       └── log_parser.py          # 로그 파싱 (에러 추출, 클래스/메서드 감지)
├── web/                           # 프론트엔드
│   ├── index.html                 # 메인 페이지
│   ├── style.css                  # 스타일
│   └── script.js                  # API 호출, UI 로직
├── config/
│   ├── config.yaml                # 메인 설정 (서버, RAG, DB 경로 등)
│   ├── llm.yaml                   # LLM/Embedding 모델 설정
│   └── security.yaml              # IP 허용 목록 설정
├── rules/
│   ├── input_rules.yaml           # 입력 필터링 규칙
│   ├── output_rules.yaml          # 출력 필터링 규칙
│   └── system_prompt.md           # LLM 시스템 프롬프트
├── knowledge/
│   ├── error_patterns.json        # 알려진 에러 패턴 정의
│   └── module_mapping.json        # 모듈-파일 매핑 정보
├── data/
│   ├── cbla.db                    # SQLite 데이터베이스
│   └── vectordb/                  # ChromaDB 데이터 (Code RAG + History RAG)
├── logs/
│   └── cbla.log                   # 애플리케이션 로그
├── .venv/                         # Python 가상환경
├── requirements.txt               # 패키지 의존성
├── run.py                         # 서버 시작 스크립트
├── run.bat                        # Windows 실행 배치
└── setup.bat                      # 초기 설정 배치
```

---

## 4. 분석 파이프라인 (핵심 로직)

`analyzer.py` - `AnalyzerService.analyze()` 메서드가 전체 파이프라인을 관장한다.

```
사용자 로그 입력
    │
    ▼
[1] 입력 검증/전처리 (input_filter.py)
    │ - 길이 검증, 민감정보 마스킹
    ▼
[2] 로그 파싱 (log_parser.py)
    │ - 에러 메시지, 클래스/메서드명, 에러 타입, 키워드 추출
    ▼
[3] Code RAG 검색 (code_rag_service.py)
    │ - 에러 메시지로 관련 소스코드 검색
    │ - 클래스/메서드명으로 검색
    │ - 키워드로 검색
    │ - 상위 10개 결과 반환
    ▼
[4] History RAG 검색 (history_rag_service.py)
    │ - 과거 유사 분석 케이스 검색 (유사도 기반)
    ▼
[5] LLM 프롬프트 구성 (analyzer.py._build_prompt)
    │ - 로그 + 파싱정보 + Code RAG 결과 + History RAG 결과 조합
    ▼
[6] LLM 호출 (llm_service.py)
    │ - Ollama gemma3:12b 모델로 분석
    │ - 시스템 프롬프트: rules/system_prompt.md
    ▼
[7] 출력 검증 (output_filter.py)
    │ - 민감정보 제거
    ▼
[8] 결과 저장
    │ - SQLite: 분석 이력 저장
    │ - History RAG: 벡터DB에 저장 (향후 유사 케이스 검색용)
    ▼
[9] 응답 반환
    - analysis_id, 분석 결과, 유사 케이스, 메타데이터
```

---

## 5. API 명세

### 분석 API
| Method | Path | 설명 |
|--------|------|------|
| POST | /api/v1/analyze | 로그 분석 요청 |

**요청:**
```json
{
    "log_text": "에러 로그 텍스트"
}
```

**응답:**
```json
{
    "status": "success",
    "analysis_id": "abc12345",
    "analysis": {
        "raw_response": "LLM 분석 결과 (마크다운)",
        "similar_cases": [
            {
                "id": "과거ID",
                "similarity": 0.85,
                "created_at": "2026-01-28",
                "error_types": ["NullReferenceException"],
                "summary": "요약",
                "is_resolved": true
            }
        ]
    },
    "metadata": {
        "processing_time_ms": 5000,
        "code_rag_docs_used": 8,
        "history_rag_docs_used": 2
    }
}
```

### 관리 API
| Method | Path | 설명 |
|--------|------|------|
| GET | /api/v1/admin/status | 시스템 상태 조회 |
| POST | /api/v1/admin/rebuild-code-rag | Code RAG 재빌드 |
| POST | /api/v1/admin/sync-git | Git 동기화 |
| GET | /api/v1/admin/code-sync-status | 코드 동기화 상태 |
| GET | /api/v1/admin/build-failures | 빌드 실패 보고서 목록 |
| GET | /api/v1/admin/build-failures/{filename} | 실패 보고서 상세 |
| GET | /api/v1/admin/build-failures/last | 마지막 빌드 실패 정보 |
| GET | /api/v1/admin/history-rag/stats | History RAG 통계 |
| GET | /api/v1/admin/history-rag/records | 분석 이력 목록 (페이지네이션) |
| GET | /api/v1/admin/history-rag/records/{id} | 분석 이력 상세 |
| PATCH | /api/v1/admin/history-rag/records/{id} | 피드백 업데이트 |
| DELETE | /api/v1/admin/history-rag/records/{id} | 이력 삭제 |
| POST | /api/v1/admin/history-rag/cleanup | 오래된 이력 정리 |

### 기타
| Method | Path | 설명 |
|--------|------|------|
| GET | / | 웹 UI (index.html) |
| GET | /health | 헬스 체크 |
| GET | /docs | Swagger API 문서 |

---

## 6. 주요 서비스 상세

### 6.1 Code RAG Builder (`code_rag_builder.py`)
- WorkBot C# 소스코드를 파싱하여 ChromaDB에 인덱싱
- **청킹 전략:**
  - `.cs` 파일: 클래스 단위 -> 메서드 단위로 분할
  - `.md` 파일: 섹션(##) 단위로 분할
  - 기타: 고정 크기(1000자, 200자 오버랩) 분할
- 중복 ID 방지: `_make_unique_id()` 메서드로 해시 기반 고유 ID 생성
- 배치 처리: 10개 단위로 ChromaDB에 저장
- 실패 추적: `FailureRecord` 클래스로 파일/청크/임베딩 실패를 기록하고 JSON 보고서 생성
- **최초 빌드 결과:** 852 파일, 4,582 청크, 약 3시간 소요

### 6.2 LLM Service (`llm_service.py`)
- `OllamaService`: LLM 텍스트 생성 (`/api/chat`)
- `OllamaEmbedding`: 비동기 임베딩 서비스
- `OllamaEmbeddingFunction`: ChromaDB용 동기 임베딩 함수
  - 재시도 로직: 3회 재시도, 2초 대기
  - 텍스트 길이 제한: 8,000자
  - 타임아웃: 60초
  - 실패 시 fallback: `[0.0] * 1024` (주의: nomic-embed-text는 768차원)

### 6.3 Log Parser (`log_parser.py`)
- 에러 메시지 추출 (ERROR, Exception, Error 패턴)
- C# 클래스명/메서드명 감지
- 에러 타입 분류 (NullReferenceException, TimeoutException 등)
- 키워드 추출
- 입력 해시 생성 (중복 감지용)

### 6.4 History RAG Service (`history_rag_service.py`)
- 분석 결과를 3가지 형태로 벡터DB에 저장: input, output, pair
- 유사 케이스 검색 시 유사도 임계값(0.8) 적용
- ChromaDB 컬렉션명: `workbot_analysis_history`

### 6.5 Database (`database.py`)
- **analysis_history**: 분석 이력 (입력, 출력, 에러타입, 피드백 등)
- **code_rag_build_logs**: RAG 빌드 로그 (빌드 시간, 파일수, 청크수 등)
- **history_rag_stats**: History RAG 통계

---

## 7. 설정 파일 가이드

### config/config.yaml
```yaml
server:
  host: "0.0.0.0"
  port: 8088              # 서버 포트 (8080은 다른 서비스와 충돌)

code_source:
  type_code: 1             # 0: Git 자동, 1: 로컬 수동
  local:
    source_path: "D:\\EDENTNS\\1. Workbot\\2. Source\\WorkBot"

rag:
  vector_db: "chromadb"
  db_path: "./data/vectordb"
  chunk_size: 1000
  chunk_overlap: 200
  code_rag:
    collection_name: "workbot_codebase"
  history_rag:
    enabled: true
    collection_name: "workbot_analysis_history"
```

### config/llm.yaml
```yaml
llm:
  provider: "ollama"
  ollama:
    base_url: "http://localhost:11434"
    model: "gemma3:12b"
    options:
      temperature: 0.3
      num_ctx: 8192
      num_predict: 4096

  embedding:
    provider: "ollama"
    base_url: "http://localhost:11434"
    model: "nomic-embed-text"       # 768차원 벡터
```

---

## 8. 실행 방법

### 사전 요구사항
1. Ollama 실행 중 (`ollama serve`)
2. 모델 설치 완료 (`ollama pull gemma3:12b`, `ollama pull nomic-embed-text`)
3. Python 가상환경 및 패키지 설치 완료

### 서버 시작
```bat
cd D:\EDENTNS\6. CS\cbla
.venv\Scripts\python.exe run.py
```
또는 `run.bat` 실행

### 접속
- 웹 UI: http://localhost:8088
- API 문서: http://localhost:8088/docs
- 헬스 체크: http://localhost:8088/health

### Code RAG 재빌드
```bash
curl -X POST http://localhost:8088/api/v1/admin/rebuild-code-rag
```
소스코드 변경 후 RAG를 갱신할 때 사용. 약 3시간 소요.

---

## 9. 알려진 이슈 및 주의사항

### 9.1 임베딩 관련
- **Embedding fallback 차원 불일치**: `llm_service.py`의 `OllamaEmbeddingFunction`에서 실패 시 `[0.0] * 1024`를 반환하는데, nomic-embed-text 모델은 768차원이다. 이 fallback이 사용되면 ChromaDB에서 "Inconsistent dimensions" 에러가 발생한다.
  - **수정 필요**: fallback 값을 `[0.0] * 768`로 변경하거나, 실패 시 fallback 대신 해당 청크를 건너뛰도록 변경
- **간헐적 Ollama 500 에러**: 대용량 텍스트 임베딩 시 Ollama가 간헐적으로 500 에러를 반환한다. 재시도 로직으로 대부분 해결되나, 일부 실패 건이 있을 수 있다.

### 9.2 빌드 성능
- 최초 빌드 시 852개 .cs 파일, 4,582개 청크 처리에 약 3시간 소요
- Ollama 임베딩 API가 동기 방식이라 순차 처리되어 느림
- 빌드 중 서버 API 응답이 느려질 수 있음

### 9.3 경로 관련
- 프로젝트 경로에 공백이 포함(`6. CS`)되어 있어 MSYS bash에서 직접 실행이 어려울 수 있음
- Windows cmd.exe를 통해 실행하거나 run.bat 사용 권장

---

## 10. 데이터베이스 스키마

### analysis_history 테이블
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | VARCHAR(36) PK | 분석 ID |
| created_at | DATETIME | 생성 시간 |
| client_ip | VARCHAR(45) | 요청 IP |
| input_hash | VARCHAR(64) | 입력 해시 (중복 감지) |
| input_text | TEXT | 입력 로그 |
| output_text | TEXT | 분석 결과 |
| error_types | TEXT (JSON) | 감지된 에러 타입 목록 |
| keywords | TEXT (JSON) | 추출된 키워드 |
| modules | TEXT (JSON) | 관련 모듈 |
| error_count | INTEGER | 에러 수 |
| processing_time_ms | INTEGER | 처리 시간 (ms) |
| code_rag_docs_used | INTEGER | Code RAG 참조 문서 수 |
| history_rag_docs_used | INTEGER | History RAG 참조 문서 수 |
| similar_case_ids | TEXT (JSON) | 유사 케이스 ID 목록 |
| is_resolved | BOOLEAN | 해결 여부 (피드백) |
| usefulness_score | INTEGER | 유용성 평점 1-5 (피드백) |
| feedback_note | TEXT | 피드백 메모 |

### code_rag_build_logs 테이블
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | INTEGER PK | 자동 증가 |
| build_time | DATETIME | 빌드 시간 |
| trigger_type | VARCHAR(20) | 트리거 유형 (manual/git_update) |
| file_count | INTEGER | 처리 파일 수 |
| chunk_count | INTEGER | 생성 청크 수 |
| build_duration_sec | INTEGER | 빌드 소요 시간 (초) |
| git_commit_hash | VARCHAR(40) | Git 커밋 해시 |
| status | VARCHAR(20) | 상태 (success/partial/error) |

---

## 11. 싱글톤 인스턴스 목록

모든 서비스는 모듈 레벨에서 싱글톤으로 생성된다:

| 변수명 | 클래스 | 파일 |
|--------|--------|------|
| `config` | `Config` | app/core/config.py |
| `db` | `Database` | app/services/database.py |
| `llm_service` | `OllamaService` | app/services/llm_service.py |
| `embedding_service` | `OllamaEmbedding` | app/services/llm_service.py |
| `embedding_function` | `OllamaEmbeddingFunction` | app/services/llm_service.py |
| `code_rag_service` | `CodeRAGService` | app/services/code_rag_service.py |
| `code_rag_builder` | `CodeRAGBuilder` | app/services/code_rag_builder.py |
| `history_rag_service` | `HistoryRAGService` | app/services/history_rag_service.py |
| `code_sync_service` | `CodeSyncService` | app/services/code_sync.py |
| `analyzer_service` | `AnalyzerService` | app/services/analyzer.py |
| `log_parser` | `LogParser` | app/services/log_parser.py |
| `input_filter` | `InputFilter` | app/filters/input_filter.py |
| `output_filter` | `OutputFilter` | app/filters/output_filter.py |

---

## 12. 트러블슈팅 가이드

### 서버가 시작되지 않을 때
1. Ollama 실행 확인: `curl http://localhost:11434/api/tags`
2. 포트 충돌 확인: config.yaml의 port 변경
3. 가상환경 확인: `.venv\Scripts\python.exe --version`

### Code RAG 검색 결과가 없을 때
1. RAG 빌드 여부 확인: `GET /api/v1/admin/status` -> code_rag.document_count
2. document_count가 0이면 재빌드: `POST /api/v1/admin/rebuild-code-rag`
3. 소스 경로 확인: config.yaml의 code_source.local.source_path

### LLM 응답이 느릴 때
1. Ollama 모델 상태 확인: `ollama list`
2. llm.yaml의 num_ctx, num_predict 값 조정
3. temperature 값 확인 (높을수록 느릴 수 있음)

### 임베딩 에러 발생 시
1. nomic-embed-text 모델 확인: `ollama list`
2. 실패 보고서 확인: `GET /api/v1/admin/build-failures`
3. Ollama 재시작 후 재빌드 시도

---

## 13. 향후 개선 가능 사항

1. **임베딩 fallback 차원 수정**: 1024 -> 768 (nomic-embed-text 기준)
2. **비동기 RAG 빌드**: 현재 동기 방식으로 3시간 소요, 비동기로 전환 시 서버 응답 개선
3. **증분 빌드**: 전체 재빌드 대신 변경된 파일만 업데이트
4. **Git 자동 동기화**: type_code=0으로 설정 시 자동 pull + 빌드
5. **다중 LLM 지원**: Anthropic, OpenAI API 지원 (config에 provider 전환)
6. **프론트엔드 고도화**: 분석 이력 조회, 대시보드, 피드백 UI

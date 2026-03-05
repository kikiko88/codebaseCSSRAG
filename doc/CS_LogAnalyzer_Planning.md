# 소스코드 기반 로그 분석 CS 시스템 기획서

## 1. 프로젝트 개요

### 1.1 프로젝트명
**CodeBase Log Analyzer (CBLA)** - 소스코드 기반 로그 분석 CS 시스템

### 1.2 목적
- 고객/내부로부터 인입되는 에러 로그를 소스코드 기반으로 분석
- 개발 코드를 RAG(Retrieval Augmented Generation)화 하여 LLM이 참조
- CS 담당자 및 개발팀의 효율적인 에러 대응 지원

### 1.3 대상 사용자
- CS 담당자 (고객 문의 대응)
- 내부 개발팀 (디버깅 지원)

### 1.4 적용 대상 프로젝트
- **1차**: WorkBot (RPA 프로그램)
- **향후**: 확장 가능한 구조로 설계

---

## 2. 시스템 아키텍처

### 2.1 전체 구조

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    CodeBase Log Analyzer (CBLA)                         │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────┐
│  사용자 (CS/개발팀)  │
│  192.168.x.x 대역   │
└─────────┬───────────┘
          │ HTTP
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Web Frontend (간단한 텍스트 입력 UI)                                    │
│  - 로그 입력창                                                          │
│  - 분석 결과 표시                                                        │
│  - IP 대역 검증 (192.168.x.x만 허용)                                    │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Backend API Server                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  1. 입력 검증 (Pre-filter)                                       │   │
│  │     - 시스템 룰 적용                                             │   │
│  │     - 금지어/민감정보 필터링                                      │   │
│  │     - 로그 형식 검증                                             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  2. RAG 검색 엔진                                                │   │
│  │     - 에러 메시지 기반 관련 코드 검색                             │   │
│  │     - 아키텍처 문서 검색                                          │   │
│  │     - 에러 패턴 DB 검색                                          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  3. LLM 호출                                                     │   │
│  │     - 시스템 프롬프트 (분석 룰)                                   │   │
│  │     - RAG 컨텍스트                                               │   │
│  │     - 사용자 로그                                                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  4. 출력 검증 (Post-filter)                                      │   │
│  │     - 응답 형식 검증                                             │   │
│  │     - 민감정보 마스킹                                            │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Code & Knowledge Base                                                   │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────────────────┐   │
│  │ Source Code   │  │ Vector DB     │  │ Error Pattern DB          │   │
│  │ (Git/Local)   │  │ (RAG Index)   │  │ (JSON)                    │   │
│  └───────────────┘  └───────────────┘  └───────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
          ▲
          │
┌─────────────────────────────────────────────────────────────────────────┐
│  Code Sync & RAG Builder (스케줄러)                                      │
│  - Git Pull (TypeCode=0) 또는 수동 경로 참조 (TypeCode=1)               │
│  - 코드 변경 감지                                                        │
│  - RAG 인덱스 재구축                                                     │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 코드 참조 방식 (TypeCode)

| TypeCode | 모드 | 설명 |
|----------|------|------|
| **0** | Git 자동 동기화 | Git에서 주기적으로 코드 Pull, 변경 시 RAG 재구축 |
| **1** | 로컬 수동 참조 | 지정된 로컬 경로의 코드 직접 참조, 수동 RAG 재구축 |

```yaml
# config.yaml 예시
code_source:
  type_code: 0  # 0: Git 자동, 1: 로컬 수동

  # TypeCode 0 설정
  git:
    repository: "https://github.com/EDEN-TNS/WorkBot.git"
    branch: "master"
    local_path: "./workspace/workbot"
    sync_interval: 3600  # 초 단위 (1시간)

  # TypeCode 1 설정
  local:
    source_path: "D:\\EDENTNS\\1. Workbot\\2. Source\\WorkBot"
```

---

## 3. 주요 기능

### 3.1 코드 동기화 및 RAG 구축

#### 3.1.1 TypeCode=0 (Git 자동 동기화)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Git 자동 동기화 프로세스                                                │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  스케줄러        │────►│  Git Pull       │────►│  변경 감지      │
│  (주기적 실행)   │     │                 │     │  (diff 체크)    │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                              ┌───────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │  변경 있음?      │
                    └────────┬────────┘
                             │
              ┌──────────────┴──────────────┐
              │ Yes                         │ No
              ▼                             ▼
    ┌─────────────────┐           ┌─────────────────┐
    │  RAG 재구축     │           │  대기           │
    │  - 코드 파싱    │           │  (다음 주기)    │
    │  - 임베딩 생성  │           └─────────────────┘
    │  - 인덱스 갱신  │
    └─────────────────┘
```

#### 3.1.2 TypeCode=1 (로컬 수동 참조)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  로컬 수동 참조 프로세스                                                 │
└─────────────────────────────────────────────────────────────────────────┘

1. 관리자가 수동으로 코드 업데이트 (복사/Pull)
2. 관리자 페이지에서 "RAG 재구축" 버튼 클릭
3. 또는 파일 변경 감지 (File Watcher) 옵션 활성화

┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  로컬 경로       │────►│  파일 변경 감지  │────►│  RAG 재구축     │
│  (설정된 경로)   │     │  (선택적)       │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

### 3.2 RAG 인덱스 구조 (듀얼 RAG)

시스템은 **2개의 RAG**를 운영합니다:
1. **Code RAG**: 소스 코드, 문서, 에러 패턴 (정적 지식)
2. **History RAG**: 과거 분석 이력 (동적 지식, 점점 축적)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Vector DB (ChromaDB / FAISS)                                           │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│  Collection 1: workbot_codebase (Code RAG)                              │
│  - 코드 변경 시 재구축                                                   │
├─────────────────────────────────────────────────────────────────────────┤
│  ├── 소스 코드 (*.cs)                                                   │
│  │   ├── 클래스 단위 청킹                                               │
│  │   ├── 메서드 단위 청킹                                               │
│  │   └── 메타데이터: 파일경로, 클래스명, 메서드명, 네임스페이스          │
│  │                                                                      │
│  ├── 아키텍처 문서 (*.md)                                               │
│  │   ├── 섹션 단위 청킹                                                 │
│  │   └── 메타데이터: 문서명, 섹션명                                     │
│  │                                                                      │
│  └── 에러 패턴 (*.json)                                                 │
│      ├── 패턴별 청킹                                                    │
│      └── 메타데이터: 에러유형, 모듈명, 심각도                           │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│  Collection 2: workbot_analysis_history (History RAG)                   │
│  - 분석 완료 시마다 자동 추가 (점점 축적)                                │
├─────────────────────────────────────────────────────────────────────────┤
│  ├── 입력 로그 (input_log)                                              │
│  │   ├── 원본 로그 텍스트                                               │
│  │   └── 메타데이터: 분석ID, 타임스탬프, 에러유형, 주요키워드            │
│  │                                                                      │
│  ├── 분석 결과 (analysis_result)                                        │
│  │   ├── LLM 응답 전문                                                  │
│  │   └── 메타데이터: 분석ID, 에러카테고리, 해결여부                     │
│  │                                                                      │
│  └── 입력-결과 쌍 (input_output_pair)                                   │
│      ├── 입력 요약 + 결과 요약 (검색 최적화용)                          │
│      └── 메타데이터: 분석ID, 유사도점수, 유용성평가                     │
└─────────────────────────────────────────────────────────────────────────┘
```

#### History RAG 활용 효과

```
┌─────────────────────────────────────────────────────────────────────────┐
│  History RAG 장점                                                        │
└─────────────────────────────────────────────────────────────────────────┘

1. 동일/유사 에러 재발생 시 → 과거 분석 결과 즉시 참조
2. CS 대응 일관성 유지 → 같은 에러에 같은 답변
3. 분석 정확도 향상 → 과거 성공 사례 학습
4. 응답 속도 향상 → 유사 케이스 캐시 효과

예시:
┌─────────────────┐
│ 새 로그 입력     │  "Null에 []를 적용할 수 없습니다"
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  History RAG 검색                                                        │
│  → 과거 유사 분석 3건 발견                                               │
│    - 2026-01-15: 웹 데이터 추출 실패 케이스 (유사도 0.95)               │
│    - 2026-01-10: API 응답 null 케이스 (유사도 0.87)                     │
│    - 2026-01-05: 변수 초기화 누락 케이스 (유사도 0.82)                  │
└─────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  LLM 호출 시 컨텍스트에 포함                                             │
│  - Code RAG 결과 (관련 소스 코드)                                        │
│  - History RAG 결과 (과거 유사 분석)  ← 추가!                           │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.3 로그 분석 프로세스 (History RAG 포함)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  로그 분석 프로세스 (7단계)                                              │
└─────────────────────────────────────────────────────────────────────────┘

입력: 에러 로그 텍스트
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 1: 입력 전처리 & 검증                                              │
│  - 로그 형식 파싱 (타임스탬프, 레벨, 메시지)                             │
│  - 민감정보 마스킹 (IP, 사용자명 등)                                     │
│  - 시스템 룰 검증 (금지어, 길이 제한 등)                                 │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 2: 키워드 추출                                                     │
│  - 에러 메시지 추출                                                      │
│  - 스택 트레이스에서 클래스/메서드명 추출                                 │
│  - 모듈명, 파일명 추출                                                   │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 3: Code RAG 검색                                                   │
│  - 에러 메시지로 관련 코드 검색                                          │
│  - 클래스/메서드명으로 소스 코드 검색                                    │
│  - 에러 패턴 DB에서 유사 패턴 검색                                       │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 4: History RAG 검색 ⭐ NEW                                         │
│  - 유사 에러 로그로 과거 분석 이력 검색                                   │
│  - 유사도 임계값 이상인 케이스만 선택 (예: 0.8 이상)                     │
│  - 최대 N개 (예: 3개) 과거 분석 결과 추출                                │
│  - 과거 분석의 해결 여부, 유용성 점수 참고                               │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 5: LLM 분석                                                        │
│  - 시스템 프롬프트 (분석 룰, 출력 형식)                                  │
│  - Code RAG 컨텍스트 (관련 코드, 문서, 패턴)                             │
│  - History RAG 컨텍스트 (과거 유사 분석 결과) ⭐ NEW                     │
│  - 사용자 로그                                                           │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 6: 출력 생성 & 검증                                                │
│  - 타임라인 분석                                                         │
│  - 예상 시나리오                                                         │
│  - 에러 원인 분석                                                        │
│  - 확인 필요 항목 (체크리스트)                                           │
│  - 유사 과거 케이스 참조 표시 (있는 경우) ⭐ NEW                         │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Step 7: History RAG 저장 ⭐ NEW                                         │
│  - 입력 로그 저장 (임베딩 생성)                                          │
│  - 분석 결과 저장 (임베딩 생성)                                          │
│  - 입력-결과 쌍 저장 (검색 최적화)                                       │
│  - 메타데이터 저장 (에러유형, 키워드, 타임스탬프)                        │
└─────────────────────────────────────────────────────────────────────────┘
```

#### History RAG 저장 상세

```
┌─────────────────────────────────────────────────────────────────────────┐
│  분석 완료 후 History RAG 저장 프로세스                                  │
└─────────────────────────────────────────────────────────────────────────┘

분석 완료
    │
    ├─────────────────────────────────────────────────────────────────────┐
    │                                                                     │
    ▼                                                                     ▼
┌─────────────────────┐                                    ┌─────────────────────┐
│  Vector DB 저장     │                                    │  RDB 저장 (SQLite)  │
│  (검색용)           │                                    │  (메타데이터)        │
├─────────────────────┤                                    ├─────────────────────┤
│  - 입력 로그 임베딩  │                                    │  - analysis_id      │
│  - 결과 임베딩      │                                    │  - input_hash       │
│  - 쌍 임베딩        │                                    │  - error_types      │
└─────────────────────┘                                    │  - keywords         │
                                                           │  - created_at       │
                                                           │  - is_resolved      │
                                                           │  - usefulness_score │
                                                           └─────────────────────┘
```

---

## 4. 시스템 룰 및 프롬프트

### 4.1 입력 검증 룰 (Pre-filter)

```yaml
# rules/input_rules.yaml

input_validation:
  # 길이 제한
  max_length: 50000  # 최대 50,000자
  min_length: 10     # 최소 10자

  # 필수 패턴 (로그 형식)
  required_patterns:
    - "\\d{4}-\\d{2}-\\d{2}"  # 날짜 형식

  # 금지 패턴
  blocked_patterns:
    - "password\\s*[:=]"
    - "secret\\s*[:=]"
    - "api[_-]?key\\s*[:=]"

  # 민감정보 마스킹
  masking_patterns:
    - pattern: "\\b\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}\\b"
      replacement: "[IP_MASKED]"
      exclude: "192.168."  # 내부 IP는 유지
    - pattern: "[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}"
      replacement: "[EMAIL_MASKED]"
```

### 4.2 시스템 프롬프트

```markdown
# rules/system_prompt.md

## 역할
당신은 WorkBot RPA 프로그램의 로그를 분석하는 전문가입니다.
소스 코드와 아키텍처 문서를 참고하여 에러를 분석합니다.

## 분석 원칙
1. 로그의 타임스탬프를 기준으로 시간순 분석
2. 에러 메시지와 스택 트레이스를 기반으로 원인 추정
3. 제공된 소스 코드 컨텍스트를 참고하여 구체적 분석
4. 확인이 필요한 항목은 체크리스트로 제시

## 출력 형식

### 1. 타임라인 분석
| 시간 | 모듈 | 동작 | 상태 |
|------|------|------|------|
| HH:MM:SS | 모듈명 | 수행 동작 | ✅/❌ |

### 2. 예상 사용자 시나리오
(로그 기반으로 사용자가 수행하려던 작업 추정)

### 3. 에러 분석
각 에러별:
- **에러 메시지**:
- **발생 위치**: 파일:라인
- **추정 원인**:
- **관련 코드**:
- **영향 범위**:

### 4. 확인 필요 항목
- [ ] 항목 1
- [ ] 항목 2

### 5. 권장 조치
(해결 방안 또는 추가 조사 필요 사항)

## 주의사항
- 확실하지 않은 내용은 "추정" 또는 "확인 필요"로 명시
- 코드 수정 제안 시 기존 코드와의 호환성 고려
- 민감정보(비밀번호, API키 등)는 절대 노출하지 않음
```

### 4.3 출력 검증 룰 (Post-filter)

```yaml
# rules/output_rules.yaml

output_validation:
  # 필수 섹션 검증
  required_sections:
    - "타임라인 분석"
    - "에러 분석"
    - "확인 필요 항목"

  # 금지 내용
  blocked_content:
    - "password"
    - "secret"
    - "api_key"
    - "credential"

  # 응답 길이 제한
  max_length: 10000
```

---

## 5. 보안 설정

### 5.1 네트워크 접근 제어

```yaml
# config/security.yaml

network:
  # 허용 IP 대역
  allowed_ip_ranges:
    - "192.168.0.0/16"    # 내부망
    - "127.0.0.1"         # 로컬호스트

  # 차단 시 응답
  blocked_response:
    status: 403
    message: "Access denied. Internal network only."
```

### 5.2 인증 (선택적)

```yaml
authentication:
  enabled: false  # 내부망이므로 기본 비활성화

  # 필요 시 활성화
  # type: "basic"  # basic, token, ldap
  # users:
  #   - username: "cs_team"
  #     password_hash: "..."
```

---

## 6. 설정 파일 구조

```
📁 config/
├── config.yaml           # 메인 설정
├── security.yaml         # 보안 설정
└── llm.yaml              # LLM 설정

📁 rules/
├── input_rules.yaml      # 입력 검증 룰
├── output_rules.yaml     # 출력 검증 룰
└── system_prompt.md      # 시스템 프롬프트

📁 knowledge/
├── error_patterns.json   # 에러 패턴 DB
├── module_mapping.json   # 모듈-기능 매핑
└── architecture/         # 아키텍처 문서
    ├── startup_process.md
    ├── communication.md
    └── ...
```

### 6.1 메인 설정 파일

```yaml
# config/config.yaml

# 서버 설정
server:
  host: "0.0.0.0"
  port: 8080
  debug: false

# 코드 소스 설정
code_source:
  type_code: 0  # 0: Git 자동, 1: 로컬 수동

  git:
    repository: "https://github.com/EDEN-TNS/WorkBot.git"
    branch: "master"
    local_path: "./workspace/workbot"
    sync_interval: 3600
    auth:
      type: "token"  # none, token, ssh
      token_env: "GIT_TOKEN"  # 환경변수에서 읽기

  local:
    source_path: "D:\\EDENTNS\\1. Workbot\\2. Source\\WorkBot"
    watch_changes: true  # 파일 변경 감지

# RAG 설정 (듀얼 RAG)
rag:
  vector_db: "chromadb"  # chromadb, faiss, pinecone
  db_path: "./data/vectordb"
  embedding_model: "text-embedding-3-small"
  chunk_size: 1000
  chunk_overlap: 200

  # Code RAG 설정
  code_rag:
    collection_name: "workbot_codebase"
    include_patterns:
      - "**/*.cs"
      - "**/*.md"
    exclude_patterns:
      - "**/bin/**"
      - "**/obj/**"
      - "**/packages/**"

  # History RAG 설정 ⭐ NEW
  history_rag:
    enabled: true
    collection_name: "workbot_analysis_history"

    # 검색 설정
    search:
      similarity_threshold: 0.8    # 유사도 임계값 (0.0 ~ 1.0)
      max_results: 3               # 최대 검색 결과 수
      include_resolved_only: false # 해결된 케이스만 포함 여부

    # 저장 설정
    storage:
      save_input: true             # 입력 로그 저장
      save_output: true            # 분석 결과 저장
      save_pair: true              # 입력-결과 쌍 저장

    # 정리 설정
    cleanup:
      max_age_days: 365            # 최대 보관 기간 (일)
      max_records: 10000           # 최대 레코드 수
      cleanup_interval: 86400      # 정리 주기 (초, 1일)

# 로깅
logging:
  level: "INFO"
  file: "./logs/cbla.log"
  max_size: "10MB"
  backup_count: 5
```

### 6.2 LLM 설정

```yaml
# config/llm.yaml

llm:
  provider: "anthropic"  # anthropic, openai, ollama

  anthropic:
    model: "claude-sonnet-4-20250514"
    api_key_env: "ANTHROPIC_API_KEY"
    max_tokens: 4096
    temperature: 0.3

  # 로컬 LLM 옵션 (내부망용)
  ollama:
    base_url: "http://localhost:11434"
    model: "llama3"

  # 요청 제한
  rate_limit:
    requests_per_minute: 30
    tokens_per_minute: 100000
```

---

## 7. 데이터베이스 스키마

### 7.1 분석 이력 (History RAG 메타데이터)

```sql
-- 분석 이력 메인 테이블 ⭐ 확장
CREATE TABLE analysis_history (
    id VARCHAR(36) PRIMARY KEY,           -- UUID
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    client_ip VARCHAR(45),

    -- 입력 정보
    input_hash VARCHAR(64) NOT NULL,      -- 입력 로그 해시 (중복 검색용)
    input_text TEXT NOT NULL,             -- 원본 입력 로그
    input_length INTEGER,

    -- 분석 결과
    output_text TEXT NOT NULL,            -- LLM 응답 전문
    output_length INTEGER,

    -- 메타데이터 (검색/필터용)
    error_types TEXT,                     -- JSON 배열: ["NullReference", "RPC"]
    keywords TEXT,                        -- JSON 배열: ["OutlookTool", "Browser2"]
    modules TEXT,                         -- JSON 배열: ["Peon.Interpreter", "Peon.Tools"]
    error_count INTEGER,

    -- 처리 정보
    processing_time_ms INTEGER,
    code_rag_docs_used INTEGER,           -- Code RAG에서 사용한 문서 수
    history_rag_docs_used INTEGER,        -- History RAG에서 참조한 과거 케이스 수
    similar_case_ids TEXT,                -- JSON 배열: 참조한 과거 케이스 ID들

    -- 평가 (나중에 업데이트 가능)
    is_resolved BOOLEAN DEFAULT NULL,     -- 해결 여부 (CS 담당자가 마킹)
    usefulness_score INTEGER DEFAULT NULL,-- 유용성 점수 (1-5)
    feedback_note TEXT,                   -- 피드백 메모

    -- 상태
    status VARCHAR(20) DEFAULT 'success'  -- success, error, filtered
);

-- 입력 해시 인덱스 (중복 검색용)
CREATE INDEX idx_analysis_history_input_hash ON analysis_history(input_hash);

-- 생성일 인덱스 (정리용)
CREATE INDEX idx_analysis_history_created_at ON analysis_history(created_at);

-- 에러 타입 인덱스 (검색용)
CREATE INDEX idx_analysis_history_error_types ON analysis_history(error_types);
```

### 7.2 RAG 관리 테이블

```sql
-- Code RAG 재구축 이력
CREATE TABLE code_rag_build_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    build_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    trigger_type VARCHAR(20),    -- manual, scheduled, git_update
    file_count INTEGER,
    chunk_count INTEGER,
    build_duration_sec INTEGER,
    git_commit_hash VARCHAR(40), -- Git 커밋 해시 (TypeCode=0일 때)
    status VARCHAR(20)
);

-- History RAG 통계
CREATE TABLE history_rag_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_records INTEGER,
    total_input_chunks INTEGER,
    total_output_chunks INTEGER,
    total_pair_chunks INTEGER,
    oldest_record_date DATETIME,
    newest_record_date DATETIME
);

-- History RAG 정리 이력
CREATE TABLE history_rag_cleanup_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cleanup_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    records_deleted INTEGER,
    chunks_deleted INTEGER,
    reason VARCHAR(50)           -- max_age, max_records, manual
);
```

### 7.3 Vector DB 컬렉션 구조 (ChromaDB)

```python
# Code RAG 컬렉션
code_collection = {
    "name": "workbot_codebase",
    "metadata": {
        "description": "WorkBot 소스 코드 및 문서",
        "type": "code"
    },
    "documents": [
        {
            "id": "cs_XzWorkBot_InitializeAsync",
            "content": "public async Task InitializeAsync()...",
            "metadata": {
                "type": "code",
                "language": "csharp",
                "file_path": "WxWorkBot/XzWorkBot.cs",
                "class_name": "XzWorkBot",
                "method_name": "InitializeAsync",
                "namespace": "WxWorkBot"
            }
        }
    ]
}

# History RAG 컬렉션
history_collection = {
    "name": "workbot_analysis_history",
    "metadata": {
        "description": "분석 이력",
        "type": "history"
    },
    "documents": [
        {
            "id": "hist_input_abc123",
            "content": "2026-01-23 18:16:42 Null에 []를 적용할 수 없습니다...",
            "metadata": {
                "type": "input",
                "analysis_id": "abc123",
                "error_types": ["NullReference"],
                "created_at": "2026-01-23T18:20:00Z"
            }
        },
        {
            "id": "hist_output_abc123",
            "content": "## 타임라인 분석\n| 시간 | 모듈 |...",
            "metadata": {
                "type": "output",
                "analysis_id": "abc123",
                "is_resolved": True,
                "usefulness_score": 4
            }
        },
        {
            "id": "hist_pair_abc123",
            "content": "입력: Null 참조 에러 발생, Peon.Squeeze 메서드\n결과: 웹 데이터 추출 실패로 인한 null 반환 추정",
            "metadata": {
                "type": "pair",
                "analysis_id": "abc123"
            }
        }
    ]
}
```

---

## 8. API 명세

### 8.1 로그 분석 API

```yaml
POST /api/v1/analyze

Request:
  Content-Type: application/json
  Body:
    {
      "log_text": "2026-01-23 18:16:42 에러 로그 내용..."
    }

Response:
  Success (200):
    {
      "status": "success",
      "analysis_id": "abc123",        # History RAG 저장용 ID
      "analysis": {
        "timeline": [...],
        "scenario": "...",
        "errors": [...],
        "checklist": [...],
        "recommendations": [...],
        "similar_cases": [            # ⭐ NEW: 유사 과거 케이스
          {
            "id": "xyz789",
            "similarity": 0.95,
            "created_at": "2026-01-15T10:00:00Z",
            "error_types": ["NullReference"],
            "summary": "웹 데이터 추출 실패 케이스",
            "is_resolved": true,
            "usefulness_score": 4
          }
        ]
      },
      "metadata": {
        "processing_time_ms": 1234,
        "code_rag_docs_used": 5,
        "history_rag_docs_used": 3    # ⭐ NEW
      }
    }

  Error (400):
    {
      "status": "error",
      "message": "Invalid log format",
      "code": "INVALID_INPUT"
    }

  Blocked (403):
    {
      "status": "blocked",
      "message": "Access denied"
    }
```

### 8.2 관리 API

```yaml
# Code RAG 재구축 (관리자용)
POST /api/v1/admin/rebuild-code-rag
Response:
  {
    "status": "started",
    "job_id": "uuid"
  }

# 시스템 상태 확인
GET /api/v1/admin/status
Response:
  {
    "status": "healthy",
    "code_rag": {
      "last_build": "2026-01-23T10:00:00Z",
      "document_count": 1234,
      "last_sync": "2026-01-23T09:00:00Z"
    },
    "history_rag": {
      "enabled": true,
      "total_records": 567,
      "oldest_record": "2026-01-01T00:00:00Z",
      "newest_record": "2026-01-23T18:00:00Z"
    }
  }

# Git 수동 동기화 (TypeCode=0일 때)
POST /api/v1/admin/sync-git
Response:
  {
    "status": "success",
    "changes_detected": true,
    "files_changed": 5
  }
```

### 8.3 History RAG 관리 API ⭐ NEW

```yaml
# History RAG 통계 조회
GET /api/v1/admin/history-rag/stats
Response:
  {
    "total_records": 567,
    "total_chunks": {
      "input": 567,
      "output": 567,
      "pair": 567
    },
    "date_range": {
      "oldest": "2026-01-01T00:00:00Z",
      "newest": "2026-01-23T18:00:00Z"
    },
    "resolution_stats": {
      "resolved": 234,
      "unresolved": 45,
      "unknown": 288
    }
  }

# 분석 이력 조회 (페이징)
GET /api/v1/admin/history-rag/records?page=1&limit=20
Response:
  {
    "records": [
      {
        "id": "abc123",
        "created_at": "2026-01-23T18:20:00Z",
        "error_types": ["NullReference"],
        "is_resolved": true,
        "usefulness_score": 4
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 567
    }
  }

# 분석 이력 상세 조회
GET /api/v1/admin/history-rag/records/{id}
Response:
  {
    "id": "abc123",
    "created_at": "2026-01-23T18:20:00Z",
    "input_text": "원본 로그...",
    "output_text": "분석 결과...",
    "error_types": ["NullReference"],
    "is_resolved": true,
    "usefulness_score": 4,
    "feedback_note": "정확한 분석이었음"
  }

# 분석 이력 평가 업데이트 (CS 담당자용)
PATCH /api/v1/admin/history-rag/records/{id}
Request:
  {
    "is_resolved": true,
    "usefulness_score": 4,
    "feedback_note": "정확한 분석이었음"
  }
Response:
  {
    "status": "success",
    "id": "abc123"
  }

# History RAG 정리 (오래된 데이터 삭제)
POST /api/v1/admin/history-rag/cleanup
Request:
  {
    "max_age_days": 365,      # 선택적
    "max_records": 10000      # 선택적
  }
Response:
  {
    "status": "success",
    "deleted_records": 123,
    "deleted_chunks": 369
  }

# 특정 분석 이력 삭제
DELETE /api/v1/admin/history-rag/records/{id}
Response:
  {
    "status": "success"
  }
```

---

## 9. 프로젝트 구조

```
📁 cbla/                              # CodeBase Log Analyzer
├── 📁 app/
│   ├── __init__.py
│   ├── main.py                       # FastAPI 앱 진입점
│   ├── 📁 api/
│   │   ├── __init__.py
│   │   ├── analyze.py                # 분석 API
│   │   └── admin.py                  # 관리 API
│   ├── 📁 core/
│   │   ├── __init__.py
│   │   ├── config.py                 # 설정 로더
│   │   ├── security.py               # IP 필터링, 인증
│   │   └── logging.py                # 로깅 설정
│   ├── 📁 services/
│   │   ├── __init__.py
│   │   ├── log_parser.py             # 로그 파서
│   │   ├── code_rag_service.py       # Code RAG 검색
│   │   ├── history_rag_service.py    # History RAG 검색/저장 ⭐ NEW
│   │   ├── llm_service.py            # LLM 호출
│   │   ├── code_sync.py              # Git/로컬 코드 동기화
│   │   ├── code_rag_builder.py       # Code RAG 인덱스 구축
│   │   └── history_rag_manager.py    # History RAG 관리 (저장/정리) ⭐ NEW
│   ├── 📁 filters/
│   │   ├── __init__.py
│   │   ├── input_filter.py           # 입력 검증
│   │   └── output_filter.py          # 출력 검증
│   └── 📁 models/
│       ├── __init__.py
│       └── schemas.py                # Pydantic 모델
│
├── 📁 web/                           # 프론트엔드
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── 📁 config/
│   ├── config.yaml
│   ├── security.yaml
│   └── llm.yaml
│
├── 📁 rules/
│   ├── input_rules.yaml
│   ├── output_rules.yaml
│   └── system_prompt.md
│
├── 📁 knowledge/
│   ├── error_patterns.json
│   ├── module_mapping.json
│   └── 📁 architecture/
│
├── 📁 workspace/                     # Git 코드 저장소
│   └── workbot/
│
├── 📁 data/
│   ├── 📁 vectordb/                  # Vector DB 저장
│   └── cbla.db                       # SQLite (이력 저장)
│
├── 📁 logs/
│   └── cbla.log
│
├── requirements.txt
├── Dockerfile
├── docker-compose.yaml
└── README.md
```

---

## 10. 기술 스택

| 구성요소 | 기술 | 비고 |
|----------|------|------|
| **Backend** | Python 3.11+ / FastAPI | 비동기 처리 |
| **Frontend** | Vanilla HTML/CSS/JS | 최소한의 UI |
| **Vector DB** | ChromaDB | 로컬 설치, 무료 |
| **Embedding** | OpenAI text-embedding-3-small | 또는 로컬 모델 |
| **LLM** | Claude API (Anthropic) | 또는 Ollama (로컬) |
| **Database** | SQLite | 이력 저장 (선택적) |
| **배포** | Docker / Docker Compose | 컨테이너화 |

---

## 11. 개발 단계

### Phase 1: 기본 기능 (MVP)
- [ ] 프로젝트 구조 생성
- [ ] 설정 파일 구조
- [ ] 로그 파서 구현
- [ ] Code RAG 인덱스 구축 (로컬 코드 기준)
- [ ] LLM 연동
- [ ] 기본 웹 UI
- [ ] IP 필터링

### Phase 2: 코드 동기화
- [ ] Git 자동 동기화 (TypeCode=0)
- [ ] 로컬 경로 참조 (TypeCode=1)
- [ ] 변경 감지 및 Code RAG 재구축
- [ ] 관리자 API (Code RAG)

### Phase 3: History RAG ⭐ NEW
- [ ] History RAG 저장 기능
- [ ] History RAG 검색 기능
- [ ] 분석 시 History RAG 컨텍스트 포함
- [ ] History RAG 관리 API
- [ ] 분석 이력 평가 기능 (해결 여부, 유용성 점수)
- [ ] History RAG 정리 기능 (오래된 데이터 삭제)

### Phase 4: 고도화
- [ ] 입력/출력 필터링 강화
- [ ] 에러 패턴 DB 확장
- [ ] 성능 최적화
- [ ] History RAG 기반 분석 정확도 모니터링

### Phase 5: 확장
- [ ] 다른 프로젝트 지원 (멀티 프로젝트)
- [ ] 사용자 피드백 대시보드
- [ ] 분석 정확도 개선 (History RAG 활용)
- [ ] 자주 발생하는 에러 리포트 자동 생성

---

## 12. 참고 사항

### 12.1 WorkBot 관련 기존 분석 문서
- `docs/WorkBot_Startup_Architecture.md` - 시작 프로세스
- `docs/JobDispatcher_Analysis.md` - JobDispatcher 분석
- `docs/WebPage_LocalHost_Connection.md` - 통신 구조

### 12.2 주요 에러 패턴 (초기 데이터)
| 에러 메시지 | 카테고리 | 모듈 |
|------------|----------|------|
| Null에 []를 적용할 수 없습니다 | NullReference | Peon.Interpreter |
| Map에 key가 없습니다 | KeyNotFound | Peon.Interpreter |
| RPC 서버를 사용할 수 없습니다 | RPC | Office Interop |
| 브라우저를 찾을 수 없습니다 | Browser | Browser2Tool |

---

*문서 작성일: 2026-01-27*
*버전: 1.1*
*변경 이력:*
- *v1.0: 초기 버전*
- *v1.1: History RAG (분석 이력 RAG) 기능 추가*

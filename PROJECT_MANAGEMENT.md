# CBLA - 프로젝트 관리 시스템 완성 가이드

## 🎯 시스템 개요

CBLA는 다양한 소스코드에 대해 CS(고객 지원) 운영을 지원하는 AI 기반 코드베이스 로그 분석 시스템입니다.

### 핵심 기능

1. **프로젝트 관리**: Git/로컬 폴더 기반 프로젝트 등록 및 관리
2. **MD 문서 생성**: 소스코드 자동 분석 및 문서화
3. **벡터 RAG**: snowflake-arctic-embed 기반 지식 검색
4. **로그 분석**: LLM 기반 에러 로그 분석 및 해결책 제시

## 📋 시스템 요구사항

| 항목 | 요구사항 |
|------|--------|
| Python | 3.11.8+ |
| CUDA | 12.6 (GPU 사용 시) |
| Ollama | 최신 버전 |
| 디스크 | 프로젝트당 2GB+ |

## 🚀 설치 및 실행

### 1단계: 초기 설정
```bash
# setup.bat 실행 (Windows)
setup.bat

# 또는 Linux/macOS
bash setup.sh  # 추가 구현 필요
```

### 2단계: Ollama 모델 설치
```bash
# LLM 모델 (선택지: gemma3:12b, llama2, mistral 등)
ollama pull gemma3:12b

# 임베딩 모델
ollama pull snowflake-arctic-embed
```

### 3단계: 서버 실행
```bash
# 개발 모드
python run.py

# 또는 배포 모드
run.bat
```

### 4단계: 접속
- **로그 분석**: http://localhost:8080
- **프로젝트 관리**: http://localhost:8080/projects.html
- **API 문서**: http://localhost:8080/docs

## 📁 프로젝트 폴더 구조

프로젝트 등록 시 자동으로 생성되는 구조:

```
workspace/projects/
├── projects.json                           # 프로젝트 메타데이터
└── {project_id}/                           # UUID 기반 프로젝트 폴더
    ├── source/                             # 소스코드
    │   ├── **/*.py, **/*.java, **/*.cs 등
    │   └── ...
    ├── knowledge/                          # MD 문서 (자동 생성)
    │   ├── module_name.md
    │   ├── folder/
    │   │   └── file_name.md
    │   └── ...
    ├── vectordb/                           # 벡터 데이터베이스
    │   ├── chroma.sqlite3                  # ChromaDB 데이터
    │   ├── {collection_id}/                # 콜렉션 데이터
    │   └── config.json                     # VectorDB 설정
    └── README.md                           # 프로젝트 정보
```

## 🔄 프로젝트 생명주기

### 1. 프로젝트 생성

#### Git 저장소에서:
```json
POST /api/projects/create
{
  "project_name": "My Project",
  "source": {
    "type": "git",
    "url": "https://github.com/user/repo.git",
    "branch": "main"
  },
  "description": "프로젝트 설명"
}
```

#### 로컬 폴더에서:
```json
POST /api/projects/create
{
  "project_name": "My Project",
  "source": {
    "type": "local",
    "local_path": "D:\\path\\to\\project"
  },
  "description": "프로젝트 설명"
}
```

**자동 처리:**
- 소스코드 복사/연계
- 폴더 구조 생성
- VectorDB 설정 파일 생성
- README 생성

### 2. MD 문서 생성

자동 또는 수동으로 MD 생성:

```
POST /api/projects/{project_id}/rebuild-md
```

#### MD 생성 규칙:

1. **단위**: 프로젝트 > 폴더 > 파일 단위
2. **파일당 1개 MD** 생성
3. **고정 템플릿** 적용:

```markdown
# 📄 module_name

## 📋 개요
파일의 목적과 설명

## 🎯 역할 및 책임
주요 책임사항 및 역할

## 🔄 주요 흐름
주요 로직 흐름도 및 설명

## 📝 구조
- 클래스 목록
- 함수 목록
- 변수 설명

## 🔗 의존성
import 목록 및 외부 의존성

## 📚 관련 함수/메서드
- `function_name()`: 설명
- `class_name.method_name()`: 설명

## 💡 사용 예시
코드 예제

## ⚠️ 주의사항
사용 시 주의점
```

### 3. VectorDB 구축 (RAG)

MD 문서를 기반으로 벡터 데이터베이스 구축:

```
POST /api/projects/{project_id}/rebuild-rag
```

**처리 과정:**
1. knowledge 폴더의 모든 MD 읽기
2. 청킹 (chunk_size: 1000, overlap: 200)
3. snowflake-arctic-embed-l-v2.0로 임베딩
4. ChromaDB에 저장

**config.json 예시:**
```json
{
  "project_name": "My Project",
  "embedding_model": "snowflake/snowflake-arctic-embed-l-v2.0",
  "collection_name": "my_project_codebase",
  "chunk_size": 1000,
  "chunk_overlap": 200,
  "created_at": "2026-01-30T10:00:00",
  "vector_db_type": "chromadb",
  "metadata": {
    "source_language": "auto",
    "include_comments": true,
    "include_docstrings": true
  }
}
```

### 4. 프로젝트 관리

#### 조회
```
GET /api/projects           # 모든 프로젝트 목록
GET /api/projects/{id}      # 특정 프로젝트 상세
```

#### 수정
```
PUT /api/projects/{id}
{
  "description": "새로운 설명"
}
```

#### 삭제
```
DELETE /api/projects/{id}
```

## 🔍 MD 기반 검색 및 RAG 활용

### 검색 흐름

```
사용자 질의
    ↓
1. MD 문서 검색 (키워드 기반)
    ↓
2. 관련 MD 문서 찾기
    ↓
3. VectorDB 검색 (임베딩 기반)
    ↓
4. 유사 문서 청크 검색
    ↓
5. LLM에 컨텍스트와 함께 전달
    ↓
6. 최종 답변 생성
```

### 프로젝트별 RAG 서비스

```python
from app.services.project_rag_service import project_rag_service

# 프로젝트 RAG 구축
result = await project_rag_service.build_project_rag(project_id)

# 프로젝트 지식 검색
results = await project_rag_service.search_project_knowledge(
    project_id=project_id,
    query="검색 질의",
    n_results=5
)

# RAG 초기화
await project_rag_service.clear_project_rag(project_id)
```

## 🎨 프론트엔드 UI

### 페이지 구성

#### 1. 로그 분석 페이지 (`/`)
- 에러 로그 입력
- 분석 결과 표시
- 유사 케이스 제시
- 피드백 수집

#### 2. 프로젝트 관리 페이지 (`/projects.html`)

##### 프로젝트 목록 탭
- 등록된 프로젝트 카드 디스플레이
- 프로젝트 정보 표시
  - 타입 (Git/로컬)
  - 소스 파일 수
  - MD 문서 수
  - 생성 날짜
- 프로젝트 액션:
  - 수정
  - MD 재생성
  - RAG 재구축
  - 삭제

##### 프로젝트 등록 탭
- 프로젝트명 입력
- 소스 타입 선택 (Git/로컬)
- Git URL 또는 로컬 경로 입력
- 브랜치 선택 (Git의 경우)
- 설명 입력
- 등록 버튼

## 📊 데이터 모델

### 프로젝트 메타데이터 (projects.json)

```json
{
  "project_id_1": {
    "project_id": "uuid",
    "project_name": "Project Name",
    "source_type": "git",
    "source_path": "/full/path",
    "source_url": "https://github.com/...",
    "branch": "main",
    "description": "Description",
    "folder_path": "/full/path/to/project",
    "vectordb_path": "/full/path/to/vectordb",
    "vectordb_collection": "project_name_codebase",
    "md_path": "/full/path/to/knowledge",
    "created_at": "2026-01-30T10:00:00",
    "updated_at": "2026-01-30T10:00:00",
    "status": "active",
    "last_md_build": "2026-01-30T10:30:00"
  }
}
```

### VectorDB 설정 (config.json)

```json
{
  "project_name": "Project Name",
  "embedding_model": "snowflake/snowflake-arctic-embed-l-v2.0",
  "collection_name": "project_name_codebase",
  "chunk_size": 1000,
  "chunk_overlap": 200,
  "created_at": "2026-01-30T10:00:00",
  "vector_db_type": "chromadb",
  "metadata": {
    "source_language": "auto",
    "include_comments": true,
    "include_docstrings": true
  }
}
```

## 🔧 API 엔드포인트

### 프로젝트 관리

| Method | Endpoint | 설명 |
|--------|----------|------|
| POST | `/api/projects/create` | 프로젝트 생성 |
| GET | `/api/projects` | 프로젝트 목록 |
| GET | `/api/projects/{id}` | 프로젝트 상세 |
| PUT | `/api/projects/{id}` | 프로젝트 수정 |
| DELETE | `/api/projects/{id}` | 프로젝트 삭제 |
| POST | `/api/projects/{id}/rebuild-md` | MD 재생성 |
| POST | `/api/projects/{id}/rebuild-rag` | RAG 재구축 |

### 로그 분석

| Method | Endpoint | 설명 |
|--------|----------|------|
| POST | `/api/analyze` | 로그 분석 |

### 시스템

| Method | Endpoint | 설명 |
|--------|----------|------|
| GET | `/health` | 헬스 체크 |
| GET | `/docs` | API 문서 (Swagger) |

## 🎓 사용 예시

### Python 클라이언트

```python
import requests
import json

BASE_URL = "http://localhost:8080"

# 1. 프로젝트 생성
project_data = {
    "project_name": "My Awesome Project",
    "source": {
        "type": "git",
        "url": "https://github.com/user/repo.git",
        "branch": "main"
    },
    "description": "My first project"
}

response = requests.post(
    f"{BASE_URL}/api/projects/create",
    json=project_data
)
result = response.json()
project_id = result['project_id']

# 2. 프로젝트 목록 조회
response = requests.get(f"{BASE_URL}/api/projects")
projects = response.json()['projects']

# 3. MD 재생성
response = requests.post(
    f"{BASE_URL}/api/projects/{project_id}/rebuild-md",
    json={"regenerate_all": True}
)

# 4. RAG 재구축
response = requests.post(
    f"{BASE_URL}/api/projects/{project_id}/rebuild-rag"
)

# 5. 로그 분석
log_data = {
    "log_text": "[ERROR] NullPointerException at line 123..."
}
response = requests.post(
    f"{BASE_URL}/api/analyze",
    json=log_data
)
analysis = response.json()
```

### cURL 예시

```bash
# 프로젝트 생성
curl -X POST http://localhost:8080/api/projects/create \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "My Project",
    "source": {
      "type": "git",
      "url": "https://github.com/user/repo.git"
    }
  }'

# 프로젝트 목록
curl http://localhost:8080/api/projects

# MD 재생성
curl -X POST http://localhost:8080/api/projects/uuid-here/rebuild-md \
  -H "Content-Type: application/json" \
  -d '{"regenerate_all": true}'
```

## 🔐 보안 고려사항

1. **Git 인증**: 비공개 저장소는 SSH 키 또는 토큰 지원 예정
2. **접근 제어**: 부족한 경우 JWT 토큰 기반 인증 추가
3. **데이터 보호**: 중요 프로젝트는 암호화 권장
4. **감사 로그**: 모든 프로젝트 변경사항 로깅

## 📈 성능 최적화

### RAG 검색 성능
- 청킹 크기 조정으로 검색 정확도 향상
- 캐싱으로 반복 쿼리 속도 개선
- 배치 인덱싱으로 RAG 구축 시간 단축

### 메모리 관리
- 프로젝트별 독립적인 VectorDB 클라이언트
- 대용량 프로젝트는 청크 크기 조정
- 주기적인 캐시 정리

## 🐛 문제 해결

### PyTorch CUDA 설치 오류
```bash
pip uninstall torch torchvision torchaudio -y
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu126
```

### VectorDB 연결 오류
- ChromaDB 버전 확인
- vectordb 폴더 권한 확인
- 디스크 공간 확인

### MD 생성 실패
- 소스 폴더 경로 확인
- Python 파일 인코딩 확인 (UTF-8)
- 메모리 확인 (대용량 파일)

## 📝 로그 위치

```
logs/
├── cbla.log         # 메인 로그
├── requests.log     # API 요청 로그
└── error.log        # 에러 로그
```

## 🎯 향후 개선 계획

1. **프로젝트 템플릿**: 자주 사용하는 프로젝트 타입 템플릿
2. **다중 언어 지원**: Python, Java, C# 등 자동 감지
3. **협업 기능**: 여러 사용자의 프로젝트 공유
4. **버전 관리**: 프로젝트 버전 기록 및 비교
5. **대시보드**: 프로젝트 통계 및 분석 대시보드
6. **알림**: 프로젝트 변경사항 알림
7. **Export**: MD, RAG 데이터 Export 기능

## 📞 지원

문제가 발생하면:
1. 로그 파일 확인 (`logs/cbla.log`)
2. API 문서 확인 (`/docs`)
3. 문제 재현 및 보고

## 📄 라이선스

내부 사용 전용

---

**마지막 업데이트**: 2026년 1월 30일

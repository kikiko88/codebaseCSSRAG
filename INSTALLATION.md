# CBLA 프로젝트 설치 및 설정 가이드

## 📋 사전 요구사항

- Python 3.11.8+
- Git
- Ollama (LLM 모델 실행용)
- CUDA 12.6 (GPU 사용 시)

## 🔧 설치 단계

### 1단계: 저장소 클론
```bash
git clone <repository-url>
cd cbla
```

### 2단계: setup.bat 실행
```bash
setup.bat
```

이 스크립트는 다음을 자동으로 수행합니다:
- Python 가상환경 생성
- requirements.txt 의존성 설치
- PyTorch (CUDA 12.6) 설치
- 필요한 디렉토리 생성

### 3단계: Ollama 설정

Ollama가 실행 중인지 확인하고 필요한 모델을 설치합니다:

```bash
# LLM 모델
ollama pull gemma3:12b

# 임베딩 모델
ollama pull snowflake-arctic-embed
```

## 📦 주요 의존성

### Core
- **FastAPI** - REST API 프레임워크
- **Uvicorn** - ASGI 서버
- **SQLAlchemy** - ORM
- **Pydantic** - 데이터 검증

### AI/ML
- **Qdrant** - 벡터 데이터베이스
- **sentence-transformers** - 임베딩 모델
- **PyTorch** - 깊은 학습 프레임워크 (CUDA 12.6)

### Code Parsers (다국어 지원)
- **javalang** - Java 파서
- **tree-sitter** - 범용 파서
- **esprima** - JavaScript 파서

### Utilities
- **GitPython** - Git 저장소 관리
- **loguru** - 로깅
- **pyyaml** - 설정 파일 처리

## 🚀 실행

### 개발 모드
```bash
python run.py
```

### 배포 모드
```bash
run.bat
```

## 📁 프로젝트 구조

```
cbla/
├── app/                    # 메인 애플리케이션
│   ├── api/               # API 라우터
│   │   ├── analyze.py     # 로그 분석
│   │   ├── admin.py       # 시스템 관리
│   │   └── projects.py    # 프로젝트 관리
│   ├── models/            # 데이터 모델
│   │   └── schemas.py     # Pydantic 스키마
│   ├── services/          # 비즈니스 로직
│   │   ├── llm_service.py
│   │   ├── project_manager.py
│   │   ├── md_generator.py
│   │   └── ...
│   ├── core/              # 핵심 설정
│   │   ├── config.py
│   │   ├── logging.py
│   │   └── security.py
│   └── main.py            # FastAPI 앱
├── config/                # 설정 파일
│   ├── config.yaml
│   ├── llm.yaml
│   └── security.yaml
├── data/                  # 데이터 저장소
│   └── vectordb/          # 벡터 데이터베이스
├── web/                   # 프론트엔드
│   ├── index.html         # 로그 분석 페이지
│   ├── projects.html      # 프로젝트 관리 페이지
│   ├── script.js
│   ├── projects.js
│   └── style.css
├── workspace/             # 프로젝트 저장소
│   └── projects/          # 등록된 프로젝트
├── requirements.txt       # 의존성 목록
├── setup.bat              # 자동 설치
└── run.py                 # 실행 스크립트
```

## 🎯 주요 기능

### 1. 프로젝트 관리
- **Git 저장소** - URL에서 자동 클론
- **로컬 폴더** - 로컬 소스코드 연계
- 폴더 구조:
  - `source/` - 소스코드
  - `vectordb/` - 벡터 데이터베이스
  - `knowledge/` - MD 문서

### 2. MD 문서 생성
- 소스코드 자동 분석
- 파일/클래스/함수 단위 MD 생성
- 고정 템플릿 적용
  - 역할 및 책임
  - 주요 흐름
  - 구조
  - 의존성
  - 함수/메서드
  - 사용 예시

### 3. 벡터 데이터베이스
- **임베딩 모델**: snowflake-arctic-embed-l-v2.0
- **백엔드**: ChromaDB
- **config.json**: 각 프로젝트별 설정 저장
  - 임베딩 모델
  - 청크 크기
  - 메타데이터

### 4. RAG 시스템
- MD 문서 기반 검색
- 코드 패턴 학습
- 이력 기반 유사 사례 검색

## 🔌 API 엔드포인트

### 프로젝트 관리
```
POST   /api/projects/create           - 프로젝트 생성
GET    /api/projects                  - 프로젝트 목록
GET    /api/projects/{project_id}     - 프로젝트 상세
PUT    /api/projects/{project_id}     - 프로젝트 수정
DELETE /api/projects/{project_id}     - 프로젝트 삭제
POST   /api/projects/{project_id}/rebuild-md  - MD 재생성
POST   /api/projects/{project_id}/rebuild-rag - RAG 재구축
```

### 로그 분석
```
POST   /api/analyze                   - 로그 분석
```

### 시스템
```
GET    /health                        - 헬스 체크
GET    /docs                          - API 문서 (Swagger)
```

## 💾 데이터베이스

### 프로젝트 메타데이터
`workspace/projects/projects.json`
```json
{
  "project_id": "uuid",
  "project_name": "프로젝트명",
  "source_type": "git|local",
  "source_path": "경로",
  "source_url": "Git URL",
  "vectordb_path": "벡터DB 경로",
  "md_path": "MD 경로",
  "created_at": "ISO datetime",
  "updated_at": "ISO datetime"
}
```

### VectorDB 설정
`workspace/projects/{project_id}/vectordb/config.json`
```json
{
  "project_name": "프로젝트명",
  "embedding_model": "snowflake/snowflake-arctic-embed-l-v2.0",
  "collection_name": "콜렉션명",
  "chunk_size": 1000,
  "chunk_overlap": 200,
  "created_at": "ISO datetime",
  "vector_db_type": "chromadb",
  "metadata": {
    "source_language": "auto",
    "include_comments": true,
    "include_docstrings": true
  }
}
```

## 🐛 문제 해결

### PyTorch CUDA 설치 실패
```bash
# 수동으로 설치
pip uninstall torch torchvision torchaudio -y
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu126
```

### CPU만 사용하는 경우
```bash
pip3 install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
```

### Ollama 연결 실패
- Ollama 실행 확인: `ollama serve`
- 포트 확인: 기본값 11434
- 모델 확인: `ollama list`

## 📝 로그

모든 로그는 `logs/` 디렉토리에 저장됩니다.
- `cbla.log` - 애플리케이션 로그
- `requests.log` - API 요청 로그

## 🔒 보안

- `config/security.yaml` - 보안 설정
- JWT 토큰 기반 인증 (필요시)
- CORS 설정 - 신뢰할 수 있는 출처 지정

## 📧 지원

문제나 질문은 이슈를 통해 보고해주세요.

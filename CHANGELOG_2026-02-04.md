# CBLA 프로젝트 수정 사항

**수정 날짜**: 2026-02-04

## 📝 변경 사항

### 1. VectorDB 변경: ChromaDB → Qdrant ✅

**상태**: 이미 구현 완료

CBLA는 이미 Qdrant를 VectorDB로 사용하고 있습니다:
- `app/services/qdrant_service.py`: Qdrant 클라이언트 래퍼 (Chroma-like API)
- `app/services/project_rag_service.py`: Qdrant 기반 RAG 서비스
- `app/services/project_manager.py`: VectorDB 설정에 `"vector_db_type": "qdrant"` 명시

**특징**:
- Chroma API 호환 래퍼로 쉬운 마이그레이션
- 프로젝트별 독립적인 Qdrant 인스턴스
- 로컬 파일 기반 저장 (`workspace/projects/{id}/vectordb/`)

---

### 2. 빈 프로젝트 생성 지원 ✅

**상태**: 구현 완료

이제 소스 코드 없이 빈 프로젝트를 생성할 수 있습니다.

#### 변경된 파일:

1. **`app/models/schemas.py`**
   - `ProjectSourceType.type`: `Optional[str]` (기본값: None)
   - `ProjectCreateRequest.source`: `Optional[ProjectSourceType]` (기본값: None)

2. **`app/services/project_manager.py`**
   - `create_project()` 메서드의 `source_type` 파라미터를 `Optional[str]`로 변경
   - `source_type`이 None일 경우 폴더 구조만 생성

3. **`app/api/projects.py`**
   - `req.source`가 None일 경우 처리 로직 추가
   - 빈 프로젝트는 MD 생성을 건너뜀

#### 사용 방법:

**빈 프로젝트 생성 (API)**:
```json
POST /api/projects/create
{
  "project_name": "My Empty Project",
  "description": "수동으로 vectordb를 추가할 프로젝트"
}
```

**빈 프로젝트 생성 (UI)**:
1. 프로젝트 관리 페이지 접속
2. "프로젝트 등록" 탭
3. 프로젝트명만 입력
4. 소스 타입 선택 안 함
5. "프로젝트 등록" 버튼 클릭

#### 생성되는 폴더 구조:

```
workspace/projects/{project_id}/
├── backup/          # 빈 폴더
├── vectordb/        # 빈 폴더 (여기에 수동으로 vectordb 추가 가능)
│   └── config.json  # 기본 설정 파일
├── addon/           # 빈 폴더
└── setting.json     # 프로젝트 설정
```

#### 수동 VectorDB 추가 방법:

1. 다른 프로젝트에서 vectordb 구축
2. `workspace/projects/{project_id}/vectordb/` 폴더에 복사
3. `config.json` 확인 및 수정 (필요시)
4. RAG 검색 사용 가능

---

## 🎯 다국어 지원 기능 설명

**질문**: "다국어 지원 추가"가 무엇인가요?

**답변**: 
현재 CBLA는 **Python 파일만** 분석하여 MD 문서를 생성합니다.

"다국어 지원"은 **다양한 프로그래밍 언어** 지원을 의미합니다:

| 언어 | 파일 확장자 | 파서 | 상태 |
|------|------------|------|------|
| Python | `.py` | AST (내장) | ✅ 지원 |
| Java | `.java` | javalang | ❌ 미지원 |
| C# | `.cs` | tree-sitter-c-sharp | ❌ 미지원 |
| JavaScript | `.js` | esprima | ❌ 미지원 |
| TypeScript | `.ts` | typescript-parser | ❌ 미지원 |
| Go | `.go` | go/parser | ❌ 미지원 |

### 구현 시 필요한 작업:

1. **파서 추가**: 각 언어별 AST 파서 라이브러리 설치
2. **MD 생성기 확장**: `md_generator.py`에 언어별 분석 로직 추가
3. **템플릿 조정**: 언어별 특성에 맞는 MD 템플릿 작성
4. **자동 감지**: 파일 확장자로 언어 자동 인식

### 예시 (Java 지원 추가):

```python
# app/services/md_generator.py

def analyze_java_file(file_path: Path) -> dict:
    """Java 파일 분석"""
    import javalang
    
    with open(file_path, 'r', encoding='utf-8') as f:
        code = f.read()
    
    tree = javalang.parse.parse(code)
    
    # 클래스, 메서드, 필드 추출
    classes = []
    for path, node in tree:
        if isinstance(node, javalang.tree.ClassDeclaration):
            classes.append({
                'name': node.name,
                'methods': [m.name for m in node.methods]
            })
    
    return {
        'classes': classes,
        'imports': [imp.path for imp in tree.imports]
    }
```

---

## 📊 현재 프로젝트 상태

### ✅ 완료된 기능
- [x] Qdrant VectorDB 통합
- [x] 빈 프로젝트 생성 지원
- [x] Python 코드 분석 및 MD 생성
- [x] 프로젝트별 독립 RAG
- [x] 로그 분석 시스템

### 🚧 개선 가능한 기능
- [ ] 다국어 지원 (Java, C#, JavaScript 등)
- [ ] 자동 언어 감지
- [ ] 프로젝트 템플릿
- [ ] 인증 및 권한 관리
- [ ] 테스트 코드 작성

---

## 🚀 다음 단계

1. **서버 실행 및 테스트**
   ```bash
   python run.py
   ```

2. **빈 프로젝트 생성 테스트**
   - http://localhost:8080/projects.html 접속
   - 프로젝트명만 입력하고 등록

3. **수동 VectorDB 추가 테스트**
   - 다른 프로젝트의 vectordb 복사
   - RAG 검색 동작 확인

---

**작성자**: Gemini AI Assistant  
**날짜**: 2026-02-04

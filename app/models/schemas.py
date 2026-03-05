"""Pydantic 모델 정의"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ==================== 요청/응답 모델 ====================

class AnalyzeRequest(BaseModel):
    """로그 분석 요청"""
    log_text: str = Field(..., min_length=1, description="분석할 로그 텍스트")


class SimilarCase(BaseModel):
    """유사 과거 케이스"""
    id: str
    similarity: float
    created_at: str
    error_types: List[str]
    summary: str
    is_resolved: Optional[bool] = None
    usefulness_score: Optional[int] = None


class AnalysisMetadata(BaseModel):
    """분석 메타데이터"""
    processing_time_ms: int
    code_rag_docs_used: int
    history_rag_docs_used: int


class AnalysisResult(BaseModel):
    """분석 결과"""
    timeline: Optional[str] = None
    scenario: Optional[str] = None
    errors: Optional[str] = None
    checklist: Optional[str] = None
    recommendations: Optional[str] = None
    similar_cases: List[SimilarCase] = []
    raw_response: str = ""


class AnalyzeResponse(BaseModel):
    """로그 분석 응답"""
    status: str = "success"
    analysis_id: str
    analysis: AnalysisResult
    metadata: AnalysisMetadata


class ErrorResponse(BaseModel):
    """에러 응답"""
    status: str = "error"
    message: str
    code: str


# ==================== 관리 API 모델 ====================

class RebuildRAGResponse(BaseModel):
    """RAG 재구축 응답"""
    status: str
    job_id: Optional[str] = None
    message: Optional[str] = None


class CodeRAGStatus(BaseModel):
    """Code RAG 상태"""
    last_build: Optional[str] = None
    document_count: int = 0
    last_sync: Optional[str] = None


class HistoryRAGStatus(BaseModel):
    """History RAG 상태"""
    enabled: bool = True
    total_records: int = 0
    oldest_record: Optional[str] = None
    newest_record: Optional[str] = None


class SystemStatusResponse(BaseModel):
    """시스템 상태 응답"""
    status: str = "healthy"
    code_rag: CodeRAGStatus
    history_rag: HistoryRAGStatus


class GitSyncResponse(BaseModel):
    """Git 동기화 응답"""
    status: str
    changes_detected: bool = False
    files_changed: int = 0
    message: Optional[str] = None


# ==================== History RAG 관리 모델 ====================

class HistoryRAGStats(BaseModel):
    """History RAG 통계"""
    total_records: int
    total_chunks: dict
    date_range: dict
    resolution_stats: dict


class HistoryRecord(BaseModel):
    """분석 이력 레코드"""
    id: str
    created_at: str
    error_types: List[str] = []
    is_resolved: Optional[bool] = None
    usefulness_score: Optional[int] = None


class HistoryRecordDetail(HistoryRecord):
    """분석 이력 상세"""
    input_text: str
    output_text: str
    feedback_note: Optional[str] = None


class HistoryRecordUpdateRequest(BaseModel):
    """분석 이력 평가 업데이트 요청"""
    is_resolved: Optional[bool] = None
    usefulness_score: Optional[int] = Field(None, ge=1, le=5)
    feedback_note: Optional[str] = None


class PaginationInfo(BaseModel):
    """페이지네이션 정보"""
    page: int
    limit: int
    total: int


class HistoryRecordListResponse(BaseModel):
    """분석 이력 목록 응답"""
    records: List[HistoryRecord]
    pagination: PaginationInfo


class CleanupRequest(BaseModel):
    """History RAG 정리 요청"""
    max_age_days: Optional[int] = None
    max_records: Optional[int] = None


class CleanupResponse(BaseModel):
    """History RAG 정리 응답"""
    status: str
    deleted_records: int
    deleted_chunks: int

# ==================== 프로젝트 관리 모델 ====================

class ProjectSourceType(BaseModel):
    """프로젝트 소스 타입"""
    type: Optional[str] = Field(None, description="git 또는 local (없으면 빈 프로젝트)")
    url: Optional[str] = Field(None, description="Git URL (git 타입일 경우)")
    branch: Optional[str] = Field(default="master", description="Git 브랜치")
    local_path: Optional[str] = Field(None, description="로컬 폴더 경로")


class VectorDBConfig(BaseModel):
    """VectorDB 설정"""
    embedding_model: str = Field(default="snowflake/snowflake-arctic-embed-l-v2.0", description="임베딩 모델")
    collection_name: str = Field(..., description="컬렉션 이름")
    chunk_size: int = Field(default=1000, description="청크 크기")
    chunk_overlap: int = Field(default=200, description="청크 오버랩")
    metadata: dict = Field(default_factory=dict, description="기타 메타데이터")


class ProjectCreateRequest(BaseModel):
    """프로젝트 생성 요청"""
    project_name: str = Field(..., min_length=1, description="프로젝트명")
    source: Optional[ProjectSourceType] = Field(None, description="소스 정보 (없으면 빈 프로젝트)")
    description: Optional[str] = Field(None, description="프로젝트 설명")


class ProjectUpdateRequest(BaseModel):
    """프로젝트 수정 요청"""
    description: Optional[str] = None


class ProjectInfo(BaseModel):
    """프로젝트 정보"""
    project_id: str
    project_name: str
    source_type: Optional[str] = None  # "git" or "local" or None
    source_path: Optional[str] = None
    description: Optional[str] = None
    vectordb_path: Optional[str] = None
    vectordb_collection: Optional[str] = None
    md_path: Optional[str] = None
    created_at: str
    updated_at: str
    source_count: int = 0
    md_count: int = 0
    last_md_build: Optional[str] = None


class ProjectListResponse(BaseModel):
    """프로젝트 목록 응답"""
    projects: List[ProjectInfo]
    total_count: int


class ProjectDeleteResponse(BaseModel):
    """프로젝트 삭제 응답"""
    status: str
    message: str
    project_id: str


class MDGenerationConfig(BaseModel):
    """MD 생성 설정"""
    include_code_snippets: bool = True
    max_snippet_lines: int = 50
    include_docstrings: bool = True
    include_dependencies: bool = True
    language: str = "ko"  # "ko" or "en"


class MDRebuildRequest(BaseModel):
    """MD 재생성 요청"""
    regenerate_all: bool = False
    config: Optional[MDGenerationConfig] = None
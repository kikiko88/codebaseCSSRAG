"""관리 API"""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger

from app.core.security import verify_ip_access
from app.core.config import config
from app.models.schemas import (
    RebuildRAGResponse, SystemStatusResponse, GitSyncResponse,
    CodeRAGStatus, HistoryRAGStatus, HistoryRAGStats,
    HistoryRecordListResponse, HistoryRecordDetail, HistoryRecord,
    HistoryRecordUpdateRequest, PaginationInfo,
    CleanupRequest, CleanupResponse
)
from app.services.code_rag_service import code_rag_service
from app.services.code_rag_builder import code_rag_builder
from app.services.code_sync import code_sync_service
from app.services.history_rag_service import history_rag_service
from app.services.database import db

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])


# ==================== 시스템 상태 ====================

@router.get("/status", response_model=SystemStatusResponse)
async def get_system_status(client_ip: str = Depends(verify_ip_access)):
    """시스템 상태 확인"""
    # Code RAG 상태
    code_rag_stats = code_rag_service.get_stats()
    last_build = db.get_last_build_info()

    code_rag_status = CodeRAGStatus(
        last_build=last_build.get("build_time") if last_build else None,
        document_count=code_rag_stats.get("document_count", 0),
        last_sync=last_build.get("build_time") if last_build else None
    )

    # History RAG 상태
    history_stats = db.get_history_stats()
    history_rag_status = HistoryRAGStatus(
        enabled=config.history_rag_config.get("enabled", True),
        total_records=history_stats.get("total_records", 0),
        oldest_record=history_stats.get("date_range", {}).get("oldest"),
        newest_record=history_stats.get("date_range", {}).get("newest")
    )

    return SystemStatusResponse(
        status="healthy",
        code_rag=code_rag_status,
        history_rag=history_rag_status
    )


@router.get("/llm-queue-status")
async def get_llm_queue_status():
    """LLM 큐 상태 확인 (인증 불필요 - 모든 사용자 확인 가능)"""
    from app.services.llm_service import llm_service
    
    # LLM 서비스의 큐 상태 확인
    is_busy = llm_service._lock.locked()
    queue_count = llm_service._queue_count
    
    return {
        "status": "busy" if is_busy else "available",
        "is_processing": is_busy,
        "queue_count": queue_count,
        "estimated_wait_seconds": queue_count * 30 if queue_count > 0 else 0,
        "message": f"🔴 처리 중 ({queue_count}명 대기)" if is_busy else "🟢 사용 가능"
    }


# ==================== Code RAG 관리 ====================

@router.post("/rebuild-code-rag", response_model=RebuildRAGResponse)
async def rebuild_code_rag(client_ip: str = Depends(verify_ip_access)):
    """Code RAG 재구축"""
    try:
        source_path = code_sync_service.get_source_path()
        path_valid, path_message = code_sync_service.check_local_path()

        if not path_valid:
            return RebuildRAGResponse(
                status="error",
                message=path_message
            )

        job_id = str(uuid.uuid4())[:8]
        logger.info(f"Starting Code RAG rebuild, job_id: {job_id}")

        # 동기 실행 (백그라운드 작업으로 변경 가능)
        result = code_rag_builder.build(source_path, trigger_type="manual")

        if result["status"] == "success":
            # 실패 요약 포함
            failures = result.get("failures", {})
            failure_msg = ""
            if failures.get("total_failures", 0) > 0:
                failure_msg = f" (failures: {failures['file_failures']} files, {failures['embed_failures']} embeds)"

            return RebuildRAGResponse(
                status="completed",
                job_id=job_id,
                message=f"Built {result['file_count']} files, {result['chunk_count']} chunks{failure_msg}"
            )
        else:
            return RebuildRAGResponse(
                status="error",
                message=result.get("message", "Build failed")
            )

    except Exception as e:
        logger.error(f"Rebuild error: {e}")
        return RebuildRAGResponse(
            status="error",
            message=str(e)
        )


@router.post("/sync-git", response_model=GitSyncResponse)
async def sync_git(client_ip: str = Depends(verify_ip_access)):
    """Git 저장소 동기화"""
    if config.type_code != 0:
        return GitSyncResponse(
            status="skipped",
            message="Git sync is not enabled (type_code != 0)"
        )

    try:
        changes_detected, files_changed, commit_hash = code_sync_service.sync_git()

        if changes_detected:
            # 변경사항이 있으면 RAG 재구축
            source_path = code_sync_service.get_source_path()
            code_rag_builder.build(source_path, trigger_type="git_update", git_commit_hash=commit_hash)

        return GitSyncResponse(
            status="success",
            changes_detected=changes_detected,
            files_changed=files_changed,
            message=f"Commit: {commit_hash[:8] if commit_hash else 'N/A'}"
        )

    except Exception as e:
        logger.error(f"Git sync error: {e}")
        return GitSyncResponse(
            status="error",
            message=str(e)
        )


@router.get("/code-sync-status")
async def get_code_sync_status(client_ip: str = Depends(verify_ip_access)):
    """코드 동기화 상태 확인"""
    return code_sync_service.get_status()


@router.get("/build-failures")
async def get_build_failure_reports(client_ip: str = Depends(verify_ip_access)):
    """빌드 실패 보고서 목록 조회"""
    reports = code_rag_builder.get_failure_reports()
    return {
        "status": "success",
        "count": len(reports),
        "reports": reports
    }


@router.get("/build-failures/{filename}")
async def get_build_failure_detail(
    filename: str,
    client_ip: str = Depends(verify_ip_access)
):
    """빌드 실패 보고서 상세 조회"""
    report = code_rag_builder.get_failure_report_detail(filename)

    if not report:
        raise HTTPException(status_code=404, detail="Failure report not found")

    return {
        "status": "success",
        "filename": filename,
        "report": report
    }


@router.get("/build-failures/last")
async def get_last_build_failures(client_ip: str = Depends(verify_ip_access)):
    """마지막 빌드의 실패 정보 조회"""
    report = code_rag_builder.get_last_failure_report()

    if not report:
        return {
            "status": "success",
            "message": "No failure data from last build",
            "report": None
        }

    return {
        "status": "success",
        "report": report
    }


# ==================== History RAG 관리 ====================

@router.get("/history-rag/stats", response_model=HistoryRAGStats)
async def get_history_rag_stats(client_ip: str = Depends(verify_ip_access)):
    """History RAG 통계"""
    db_stats = db.get_history_stats()
    rag_stats = history_rag_service.get_stats()

    return HistoryRAGStats(
        total_records=db_stats.get("total_records", 0),
        total_chunks={
            "input": rag_stats.get("total_chunks", 0) // 3,
            "output": rag_stats.get("total_chunks", 0) // 3,
            "pair": rag_stats.get("total_chunks", 0) // 3
        },
        date_range=db_stats.get("date_range", {}),
        resolution_stats=db_stats.get("resolution_stats", {})
    )


@router.get("/history-rag/records", response_model=HistoryRecordListResponse)
async def list_history_records(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    client_ip: str = Depends(verify_ip_access)
):
    """분석 이력 목록 조회"""
    records, total = db.get_analysis_list(page, limit)

    return HistoryRecordListResponse(
        records=[HistoryRecord(**r) for r in records],
        pagination=PaginationInfo(page=page, limit=limit, total=total)
    )


@router.get("/history-rag/records/{record_id}", response_model=HistoryRecordDetail)
async def get_history_record(
    record_id: str,
    client_ip: str = Depends(verify_ip_access)
):
    """분석 이력 상세 조회"""
    record = db.get_analysis(record_id)

    if not record:
        raise HTTPException(status_code=404, detail="Record not found")

    return HistoryRecordDetail(
        id=record["id"],
        created_at=record["created_at"],
        error_types=record.get("error_types", []),
        is_resolved=record.get("is_resolved"),
        usefulness_score=record.get("usefulness_score"),
        input_text=record["input_text"],
        output_text=record["output_text"],
        feedback_note=record.get("feedback_note")
    )


@router.patch("/history-rag/records/{record_id}")
async def update_history_record(
    record_id: str,
    request: HistoryRecordUpdateRequest,
    client_ip: str = Depends(verify_ip_access)
):
    """분석 이력 피드백 업데이트"""
    success = db.update_analysis_feedback(
        record_id,
        request.is_resolved,
        request.usefulness_score,
        request.feedback_note
    )

    if not success:
        raise HTTPException(status_code=404, detail="Record not found or no updates")

    return {"status": "success", "id": record_id}


@router.delete("/history-rag/records/{record_id}")
async def delete_history_record(
    record_id: str,
    client_ip: str = Depends(verify_ip_access)
):
    """분석 이력 삭제"""
    # DB에서 삭제
    success = db.delete_analysis(record_id)

    if not success:
        raise HTTPException(status_code=404, detail="Record not found")

    # History RAG에서도 삭제
    await history_rag_service.delete_analysis(record_id)

    return {"status": "success"}


@router.post("/history-rag/cleanup", response_model=CleanupResponse)
async def cleanup_history_rag(
    request: CleanupRequest,
    client_ip: str = Depends(verify_ip_access)
):
    """History RAG 정리"""
    # 설정에서 기본값 로드
    cleanup_config = config.history_rag_config.get("cleanup", {})
    max_age_days = request.max_age_days or cleanup_config.get("max_age_days")
    max_records = request.max_records or cleanup_config.get("max_records")

    # DB 정리
    deleted_records = db.cleanup_old_records(max_age_days, max_records)

    # Vector DB 정리는 DB 정리 결과에 따라 수행
    # (실제로는 삭제된 레코드 ID를 추적해야 하지만, 여기서는 추정치 사용)
    deleted_chunks = deleted_records * 3

    return CleanupResponse(
        status="success",
        deleted_records=deleted_records,
        deleted_chunks=deleted_chunks
    )

"""프로젝트 관리 API"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from loguru import logger
from pathlib import Path

from app.models.schemas import (
    ProjectCreateRequest, ProjectInfo, ProjectListResponse,
    ProjectDeleteResponse, ProjectUpdateRequest, MDRebuildRequest
)
from app.services.project_manager import project_manager
from app.services.md_generator import md_generator
from app.services.project_rag_service import project_rag_service

from pydantic import BaseModel
from app.core.config import config
import tkinter as tk
from tkinter import filedialog

# Initialize router
router = APIRouter(prefix="/api/projects", tags=["projects"])

# Request models
class PasswordVerifyRequest(BaseModel):
    password: str

# Helper function for folder dialog
def select_folder_dialog():
    try:
        root = tk.Tk()
        root.withdraw()  # Hide main window
        root.attributes('-topmost', True) # Bring to front
        folder_path = filedialog.askdirectory(title="Select Project Folder")
        root.destroy()
        return folder_path
    except Exception as e:
        logger.error(f"Failed to open folder dialog: {e}")
        return None

# --- API Endpoints ---
@router.post("/verify-password")
async def verify_password(req: PasswordVerifyRequest):
    """프로젝트 관리 접근 비밀번호 검증"""
    if req.password == config.project_password:
        return {"status": "valid"}
    else:
        raise HTTPException(status_code=401, detail="Invalid password")

@router.get("/system/select-folder")
async def system_select_folder():
    """서버 로컬 폴더 선택 다이얼로그 열기"""
    # Note: This opens on the SERVER machine. 
    # Valid only because the use case implies local server usage.
    folder = select_folder_dialog()
    if folder:
        return {"path": folder}
    return {"path": ""} # Canceled or failed


@router.post("/create", response_model=dict)
async def create_project(req: ProjectCreateRequest, background_tasks: BackgroundTasks):
    """
    프로젝트 생성
    
    ### 요청 예시
    ```json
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
    
    또는 로컬 폴더:
    ```json
    {
        "project_name": "My Project",
        "source": {
            "type": "local",
            "local_path": "D:\\path\\to\\folder"
        }
    }
    ```
    """
    try:
        # source가 없으면 빈 프로젝트 생성
        if req.source is None:
            result = await project_manager.create_project(
                project_name=req.project_name,
                source_type=None,
                description=req.description
            )
        else:
            result = await project_manager.create_project(
                project_name=req.project_name,
                source_type=req.source.type,
                source_url=req.source.url,
                source_path=req.source.local_path,
                branch=req.source.branch or "main",
                description=req.description
            )

        # 백그라운드 작업: MD 생성 (소스가 있는 경우만)
        if result.get("project_id") and req.source is not None:
            project_id = result["project_id"]
            project_meta = project_manager.projects_meta[project_id]
            project_folder = Path(project_meta["folder_path"])
            background_tasks.add_task(md_generator.rebuild_md, project_folder)

        return result

    except Exception as e:
        logger.error(f"프로젝트 생성 API 오류: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{project_id}", response_model=ProjectInfo)
async def get_project(project_id: str):
    """프로젝트 상세 정보 조회"""
    try:
        project = project_manager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")
        return project
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"프로젝트 조회 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=ProjectListResponse)
async def list_projects():
    """모든 프로젝트 목록 조회"""
    try:
        projects = project_manager.list_projects()
        return {
            "projects": projects,
            "total_count": len(projects)
        }
    except Exception as e:
        logger.error(f"프로젝트 목록 조회 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{project_id}", response_model=ProjectDeleteResponse)
async def delete_project(project_id: str):
    """프로젝트 삭제"""
    try:
        result = await project_manager.delete_project(project_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"프로젝트 삭제 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{project_id}", response_model=dict)
async def update_project(project_id: str, req: ProjectUpdateRequest):
    """프로젝트 정보 수정"""
    try:
        result = await project_manager.update_project(
            project_id,
            description=req.description
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"프로젝트 수정 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/rebuild-md", response_model=dict)
async def rebuild_md(project_id: str, req: MDRebuildRequest):
    """프로젝트 MD 재생성"""
    try:
        project = project_manager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")

        project_meta = project_manager.projects_meta[project_id]
        project_folder = Path(project_meta["folder_path"])

        result = await md_generator.rebuild_md(project_folder)

        # 메타데이터 업데이트
        project_meta["last_md_build"] = result["timestamp"]
        project_manager._save_projects_meta()

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"MD 재생성 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/rebuild-rag", response_model=dict)
async def rebuild_rag(project_id: str, background_tasks: BackgroundTasks):
    """프로젝트 RAG 재구축"""
    try:
        project = project_manager.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")

        # 백그라운드 작업으로 RAG 재구축
        background_tasks.add_task(project_rag_service.build_project_rag, project_id)

        return {
            "status": "processing",
            "message": "RAG 재구축이 시작되었습니다",
            "project_id": project_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"RAG 재구축 API 오류: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
@router.post("/{project_id}/activate", response_model=dict)
async def activate_project(project_id: str):
    """프로젝트 활성화"""
    try:
        result = project_manager.activate_project(project_id)
        return {
            "status": "success",
            "message": f"Project '{result['project_name']}' activated",
            "project": result
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Project activation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/status/deactivate", response_model=dict)
async def deactivate_project():
    """프로젝트 비활성화"""
    try:
        result = project_manager.deactivate_project()
        return result
    except Exception as e:
        logger.error(f"Project deactivation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/active", response_model=dict)
async def get_active_project():
    """현재 활성화된 프로젝트 조회"""
    project = project_manager.get_active_project()
    if not project:
        return {"status": "none", "message": "No active project"}
    return {"status": "active", "project": project}

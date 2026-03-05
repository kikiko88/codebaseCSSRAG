"""프로젝트 관리 서비스"""
import json
import asyncio
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from loguru import logger
import shutil
import uuid
import subprocess

from app.core.config import config


class ProjectManager:
    """프로젝트 생성, 관리, 삭제"""

    def __init__(self):
        self.projects_root = Path("workspace/projects")
        self.projects_root.mkdir(parents=True, exist_ok=True)
        self.projects_meta_file = self.projects_root / "projects.json"
        self._load_projects_meta()
        self.active_project_id: Optional[str] = None

    def _load_projects_meta(self):
        """프로젝트 메타데이터 로드"""
        if self.projects_meta_file.exists():
            with open(self.projects_meta_file, 'r', encoding='utf-8') as f:
                self.projects_meta = json.load(f)
        else:
            self.projects_meta = {}

    def _save_projects_meta(self):
        """프로젝트 메타데이터 저장"""
        with open(self.projects_meta_file, 'w', encoding='utf-8') as f:
            json.dump(self.projects_meta, f, indent=2, ensure_ascii=False)

    async def create_project(self, project_name: str, source_type: Optional[str] = None, 
                           source_url: Optional[str] = None,
                           source_path: Optional[str] = None,
                           branch: str = "main",
                           description: Optional[str] = None) -> dict:
        """
        프로젝트 생성
        - 폴더 구조: backup, vectordb, addon
        - setting.json 생성
        - source_type이 없으면 빈 프로젝트 생성 (폴더만)
        """
        try:
            project_id = str(uuid.uuid4())
            project_folder = self.projects_root / project_id
            project_folder.mkdir(parents=True, exist_ok=True)

            # 1. New Folder Structure
            backup_folder = project_folder / "backup"
            vectordb_folder = project_folder / "vectordb"
            addon_folder = project_folder / "addon"

            backup_folder.mkdir(exist_ok=True)
            vectordb_folder.mkdir(exist_ok=True)
            addon_folder.mkdir(exist_ok=True)

            # 2. Source Handling (Save to backup) - OPTIONAL
            actual_source_path = None
            
            if source_type == "git":
                if not source_url:
                    raise ValueError("Git URL is required")
                logger.info(f"Git Clone started: {source_url}")
                # Clone only (no push/commit capability intended for service PC)
                await self._clone_git_repo(source_url, str(backup_folder), branch)
                actual_source_path = str(backup_folder)
            elif source_type == "local":
                # 로컬 경로는 선택사항 (RAG는 외부에서 제공)
                if source_path:
                    # Copy original source to backup
                    await self._link_local_folder(source_path, str(backup_folder))
                    actual_source_path = source_path
                else:
                    # 경로 없이 빈 프로젝트 생성
                    logger.info(f"Creating empty local project: {project_name}")
                    actual_source_path = None
            elif source_type:
                # source_type이 있지만 git/local이 아닌 경우
                raise ValueError(f"Unsupported source type: {source_type}")
            else:
                # source_type이 없으면 빈 프로젝트 생성
                logger.info(f"Creating empty project: {project_name}")

            # 3. Create setting.json
            # VectorDB 컬렉션 이름 생성
            collection_name = f"{project_name.lower().replace(' ', '_')}_codebase"
            
            setting_data = {
                "project_id": project_id,
                "project_name": project_name,
                "source_type": source_type,
                "source_url": source_url,
                "source_path": actual_source_path, # Path where it came from or where it is
                "branch": branch,
                "description": description,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "backup_path": str(backup_folder),
                "vectordb_path": str(vectordb_folder),
                "vectordb_collection": collection_name,
                "addon_path": str(addon_folder),
                "md_path": str(addon_folder)  # MD 파일은 addon 폴더에 저장
            }
            
            setting_file = project_folder / "setting.json"
            with open(setting_file, 'w', encoding='utf-8') as f:
                json.dump(setting_data, f, indent=2, ensure_ascii=False)

            # 4. Default VectorDB Config (in vectordb folder)
            self._create_vectordb_config(project_name, vectordb_folder)

            # 5. Register in global projects.json (Registry)
            self.projects_meta[project_id] = {
                "project_id": project_id,
                "project_name": project_name,
                "folder_path": str(project_folder),
                "created_at": setting_data["created_at"]
            }
            self._save_projects_meta()

            logger.info(f"Project created: {project_name} ({project_id})")
            return {
                "status": "success",
                "project_id": project_id,
                "message": f"Project '{project_name}' created successfully."
            }

        except Exception as e:
            logger.error(f"Project creation failed: {str(e)}")
            # Cleanup on failure
            if 'project_folder' in locals() and project_folder.exists():
                shutil.rmtree(project_folder)
            raise

    def activate_project(self, project_id: str) -> dict:
        """프로젝트 활성화"""
        if project_id not in self.projects_meta:
            raise ValueError(f"Project not found: {project_id}")

        self.active_project_id = project_id
        logger.info(f"Project activated: {project_id}")
        return self.get_active_project()

    def deactivate_project(self) -> dict:
        """프로젝트 비활성화"""
        if not self.active_project_id:
            return {"status": "none", "message": "No active project to deactivate"}

        deactivated_id = self.active_project_id
        self.active_project_id = None
        logger.info(f"Project deactivated: {deactivated_id}")
        return {"status": "success", "message": f"Project {deactivated_id} deactivated"}

    def get_active_project(self) -> Optional[dict]:
        """활성 프로젝트 정보 반환"""
        if not self.active_project_id:
            return None
            
        pro_meta = self.projects_meta.get(self.active_project_id)
        if not pro_meta:
            self.active_project_id = None
            return None

        # Load details from setting.json
        try:
            folder = Path(pro_meta["folder_path"])
            setting_file = folder / "setting.json"
            if setting_file.exists():
                with open(setting_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load active project settings: {e}")
            return None
        
        return pro_meta # Fallback


    async def _clone_git_repo(self, git_url: str, target_path: str, branch: str):
        """Git 저장소 클론"""
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: subprocess.run(
                    ["git", "clone", "-b", branch, git_url, target_path],
                    check=True,
                    capture_output=True,
                    text=True  # Important to get string output
                )
            )
            logger.info(f"Git 클론 완료: {git_url}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Git 클론 실패: {e.stderr.decode()}")
            raise

    async def _link_local_folder(self, source_path: str, target_path: str):
        """로컬 폴더 연계"""
        try:
            source = Path(source_path)
            target = Path(target_path)

            if not source.exists():
                raise FileNotFoundError(f"소스 폴더를 찾을 수 없음: {source_path}")

            # 파일 복사 (심링크 대신 복사 사용 - Windows 호환성)
            for item in source.rglob("*"):
                if item.is_file():
                    rel_path = item.relative_to(source)
                    dest_file = target / rel_path
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest_file)

            logger.info(f"로컬 폴더 연계 완료: {source_path}")
        except Exception as e:
            logger.error(f"로컬 폴더 연계 실패: {str(e)}")
            raise

    def _create_vectordb_config(self, project_name: str, vectordb_folder: Path) -> dict:
        """VectorDB 설정 파일 생성"""
        config_data = {
            "project_name": project_name,
            "embedding_model": "snowflake/snowflake-arctic-embed-l-v2.0",
            "collection_name": f"{project_name.lower().replace(' ', '_')}_codebase",
            "chunk_size": 1000,
            "chunk_overlap": 200,
            "created_at": datetime.now().isoformat(),
            "vector_db_type": "qdrant",
            "metadata": {
                "source_language": "auto",
                "include_comments": True,
                "include_docstrings": True
            }
        }

        config_path = vectordb_folder / "config.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)

        return config_data

    def get_project(self, project_id: str) -> Optional[dict]:
        """프로젝트 정보 조회"""
        if project_id not in self.projects_meta:
            logger.warning(f"Project not found: {project_id}")
            return None

        # Try to load full details from setting.json
        try:
            meta = self.projects_meta[project_id]
            folder = Path(meta["folder_path"])
            setting_file = folder / "setting.json"
            if setting_file.exists():
                with open(setting_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load setting.json for project {project_id}: {e}")
            
        return self.projects_meta[project_id]

    def list_projects(self) -> List[dict]:
        """모든 프로젝트 목록"""
        projects = []
        for project_id in self.projects_meta:
            project = self.get_project(project_id)
            if project:
                # 추가 정보 계산 (안전하게 처리)
                try:
                    # 파일 개수 계산은 성능 이슈(Blocking)로 인해 일시 제거
                    # 대용량 프로젝트의 경우 rglob이 서버를 멈추게 함
                    project["source_count"] = 0
                    project["md_count"] = 0
                except Exception as e:
                    logger.warning(f"Failed to calculate stats for project {project_id}: {e}")
                    project["source_count"] = 0
                    project["md_count"] = 0
                
                projects.append(project)
        return projects

    async def delete_project(self, project_id: str) -> dict:
        """프로젝트 삭제"""
        try:
            if project_id not in self.projects_meta:
                raise ValueError(f"프로젝트를 찾을 수 없음: {project_id}")

            meta = self.projects_meta[project_id]
            
            # folder_path가 없으면 project_id로부터 구성
            if "folder_path" in meta:
                project_folder = Path(meta["folder_path"])
            else:
                project_folder = self.projects_root / project_id
                logger.warning(f"folder_path missing in metadata, using: {project_folder}")

            # 폴더 삭제
            if project_folder.exists():
                shutil.rmtree(project_folder)
                logger.info(f"프로젝트 폴더 삭제: {project_folder}")
            else:
                logger.warning(f"프로젝트 폴더가 존재하지 않음: {project_folder}")

            # 메타데이터 삭제
            project_name = meta.get("project_name", project_id)
            del self.projects_meta[project_id]
            self._save_projects_meta()

            logger.info(f"프로젝트 삭제 완료: {project_id}")
            return {
                "status": "success",
                "message": f"프로젝트 '{project_name}'이 삭제되었습니다",
                "project_id": project_id
            }
        except Exception as e:
            logger.error(f"프로젝트 삭제 실패: {str(e)}")
            raise

    async def update_project(self, project_id: str, **kwargs) -> dict:
        """프로젝트 정보 수정"""
        try:
            if project_id not in self.projects_meta:
                raise ValueError(f"프로젝트를 찾을 수 없음: {project_id}")

            meta = self.projects_meta[project_id]

            # 수정 가능한 필드
            if "description" in kwargs:
                meta["description"] = kwargs["description"]

            meta["updated_at"] = datetime.now().isoformat()
            self._save_projects_meta()

            logger.info(f"프로젝트 정보 수정: {project_id}")
            return {
                "status": "success",
                "message": "프로젝트 정보가 수정되었습니다",
                "project_id": project_id
            }
        except Exception as e:
            logger.error(f"프로젝트 수정 실패: {str(e)}")
            raise


# 전역 인스턴스
project_manager = ProjectManager()

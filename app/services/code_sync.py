"""코드 동기화 서비스"""
import os
from pathlib import Path
from typing import Optional, Tuple
from loguru import logger

from app.core.config import config


class CodeSyncService:
    """Git/로컬 코드 동기화 서비스"""

    def __init__(self):
        self.type_code = config.type_code
        self.git_config = config.git_config
        self.local_source_path = config.local_source_path

    def get_source_path(self) -> str:
        """현재 설정에 따른 소스 코드 경로 반환"""
        if self.type_code == 0:
            # Git 모드
            return str(config.base_path / self.git_config.get("local_path", "./workspace/workbot"))
        else:
            # 로컬 모드
            return self.local_source_path

    def sync_git(self) -> Tuple[bool, int, Optional[str]]:
        """
        Git 저장소 동기화

        Returns:
            (changes_detected, files_changed, commit_hash)
        """
        if self.type_code != 0:
            return False, 0, None

        try:
            import git

            repo_url = self.git_config.get("repository", "")
            branch = self.git_config.get("branch", "master")
            local_path = config.base_path / self.git_config.get("local_path", "./workspace/workbot")

            # 로컬 경로 생성
            local_path.mkdir(parents=True, exist_ok=True)

            if (local_path / ".git").exists():
                # 기존 저장소 업데이트
                repo = git.Repo(local_path)
                old_commit = repo.head.commit.hexsha

                # fetch and pull
                origin = repo.remote("origin")
                origin.fetch()

                # 변경사항 확인
                commits_behind = list(repo.iter_commits(f"HEAD..origin/{branch}"))

                if commits_behind:
                    origin.pull()
                    new_commit = repo.head.commit.hexsha

                    # 변경된 파일 수 계산
                    diff = repo.git.diff("--stat", old_commit, new_commit)
                    files_changed = diff.count("\n") - 1 if diff else 0

                    logger.info(f"Git sync completed: {files_changed} files changed")
                    return True, files_changed, new_commit
                else:
                    logger.info("Git sync: no changes")
                    return False, 0, repo.head.commit.hexsha

            else:
                # 새로 클론
                logger.info(f"Cloning repository: {repo_url}")
                repo = git.Repo.clone_from(repo_url, local_path, branch=branch)
                commit_hash = repo.head.commit.hexsha

                # 파일 수 계산
                files_changed = sum(1 for _ in local_path.rglob("*") if _.is_file())

                logger.info(f"Git clone completed: {files_changed} files")
                return True, files_changed, commit_hash

        except ImportError:
            logger.error("GitPython not installed")
            return False, 0, None
        except Exception as e:
            logger.error(f"Git sync error: {e}")
            return False, 0, None

    def check_local_path(self) -> Tuple[bool, str]:
        """로컬 경로 확인"""
        path = Path(self.get_source_path())

        if not path.exists():
            return False, f"Path does not exist: {path}"

        if not path.is_dir():
            return False, f"Path is not a directory: {path}"

        # 파일 존재 확인
        cs_files = list(path.rglob("*.cs"))
        if not cs_files:
            return False, f"No .cs files found in: {path}"

        return True, f"Found {len(cs_files)} .cs files"

    def get_status(self) -> dict:
        """동기화 상태 반환"""
        source_path = self.get_source_path()
        path_valid, path_message = self.check_local_path()

        status = {
            "type_code": self.type_code,
            "mode": "git" if self.type_code == 0 else "local",
            "source_path": source_path,
            "path_valid": path_valid,
            "path_message": path_message
        }

        if self.type_code == 0:
            try:
                import git
                local_path = Path(source_path)
                if (local_path / ".git").exists():
                    repo = git.Repo(local_path)
                    status["git_commit"] = repo.head.commit.hexsha[:8]
                    status["git_branch"] = repo.active_branch.name
            except Exception:
                pass

        return status


# 싱글톤 인스턴스
code_sync_service = CodeSyncService()

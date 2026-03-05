"""Code RAG 빌더 - Qdrant 기반"""
import os
import re
import fnmatch
import time
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Generator, Set, Optional
from .qdrant_service import QdrantClientWrapper as QdrantClient
from loguru import logger

from app.core.config import config
from app.services.llm_service import embedding_function
from app.services.database import db


class FailureRecord:
    """실패 기록"""

    def __init__(self):
        self.file_failures: List[Dict] = []  # 파일 읽기 실패
        self.chunk_failures: List[Dict] = []  # 청크 처리 실패
        self.embed_failures: List[Dict] = []  # 임베딩 실패

    def add_file_failure(self, file_path: str, error: str):
        """파일 실패 기록"""
        self.file_failures.append({
            "file_path": file_path,
            "error": str(error),
            "timestamp": datetime.now().isoformat()
        })

    def add_chunk_failure(self, file_path: str, chunk_id: str, error: str):
        """청크 처리 실패 기록"""
        self.chunk_failures.append({
            "file_path": file_path,
            "chunk_id": chunk_id,
            "error": str(error),
            "timestamp": datetime.now().isoformat()
        })

    def add_embed_failure(self, batch_ids: List[str], error: str):
        """임베딩 실패 기록"""
        self.embed_failures.append({
            "batch_ids": batch_ids,
            "batch_size": len(batch_ids),
            "error": str(error),
            "timestamp": datetime.now().isoformat()
        })

    def get_summary(self) -> Dict:
        """실패 요약"""
        return {
            "file_failures": len(self.file_failures),
            "chunk_failures": len(self.chunk_failures),
            "embed_failures": len(self.embed_failures),
            "total_failures": len(self.file_failures) + len(self.chunk_failures) + len(self.embed_failures)
        }

    def to_dict(self) -> Dict:
        """전체 실패 기록 반환"""
        return {
            "summary": self.get_summary(),
            "file_failures": self.file_failures,
            "chunk_failures": self.chunk_failures,
            "embed_failures": self.embed_failures
        }

    def save_to_file(self, output_path: Path):
        """실패 기록을 파일로 저장"""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        logger.info(f"Failure report saved to: {output_path}")


class CodeRAGBuilder:
    """Code RAG 인덱스 구축"""

    def __init__(self):
        self.rag_config = config.rag_config
        self.code_rag_config = config.code_rag_config
        self.collection_name = self.code_rag_config.get("collection_name", "workbot_codebase")
        self.db_path = config.vector_db_path

        self.chunk_size = self.rag_config.get("chunk_size", 1000)
        self.chunk_overlap = self.rag_config.get("chunk_overlap", 200)

        self.include_patterns = self.code_rag_config.get("include_patterns", ["**/*.cs", "**/*.md"])
        self.exclude_patterns = self.code_rag_config.get("exclude_patterns", ["**/bin/**", "**/obj/**"])

        # 중복 ID 방지를 위한 집합
        self._used_ids: Set[str] = set()

        # 실패 기록
        self._failures: Optional[FailureRecord] = None

    def _make_unique_id(self, base_id: str) -> str:
        """고유 ID 생성"""
        # 특수문자 제거
        clean_id = re.sub(r'[^a-zA-Z0-9_-]', '_', base_id)

        if clean_id not in self._used_ids:
            self._used_ids.add(clean_id)
            return clean_id

        # 중복 시 해시 추가
        counter = 1
        while True:
            new_id = f"{clean_id}_{counter}"
            if new_id not in self._used_ids:
                self._used_ids.add(new_id)
                return new_id
            counter += 1

    def build(self, source_path: str, trigger_type: str = "manual",
              git_commit_hash: str = None, 
              db_path: str = None, 
              collection_name: str = None) -> Dict:
        """Code RAG 인덱스 구축"""
        start_time = time.time()
        logger.info(f"Starting Code RAG build from: {source_path}")

        # Set target DB path and collection
        target_db_path = str(db_path) if db_path else str(self.db_path)
        target_collection_name = collection_name if collection_name else self.collection_name
        
        logger.info(f"Target DB: {target_db_path}, Collection: {target_collection_name}")

        # 사용된 ID 초기화
        self._used_ids.clear()

        # 실패 기록 초기화
        self._failures = FailureRecord()

        try:
            # Qdrant 클라이언트
            Path(target_db_path).mkdir(parents=True, exist_ok=True)
            client = QdrantClient(
                path=target_db_path,
                embedding_function=embedding_function
            )

            # 기존 컬렉션 삭제 후 재생성
            try:
                client.delete_collection(target_collection_name)
            except Exception:
                pass

            collection = client.create_collection(
                name=target_collection_name,
                description="WorkBot source code and documents"
            )

            # 파일 수집 및 인덱싱
            file_count = 0
            chunk_count = 0

            for file_path in self._get_files(source_path):
                try:
                    chunks = self._process_file(file_path, source_path)
                    if chunks:
                        for chunk in chunks:
                            try:
                                collection.add(
                                    ids=[chunk["id"]],
                                    documents=[chunk["content"]],
                                    metadatas=[chunk["metadata"]]
                                )
                                chunk_count += 1
                            except Exception as e:
                                logger.warning(f"Chunk add error: {e}")
                                self._failures.add_embed_failure([chunk["id"]], str(e))

                        file_count += 1

                except Exception as e:
                    logger.warning(f"Error processing file {file_path}: {e}")
                    self._failures.add_file_failure(str(file_path), str(e))
                    continue

            # 에러 패턴 추가
            error_chunks = self._load_error_patterns()
            if error_chunks:
                try:
                    collection.add(
                        documents=[c["content"] for c in error_chunks],
                        metadatas=[c["metadata"] for c in error_chunks],
                        ids=[c["id"] for c in error_chunks]
                    )
                    chunk_count += len(error_chunks)
                except Exception as e:
                    logger.warning(f"Error pattern add error: {e}")
                    self._failures.add_embed_failure([c["id"] for c in error_chunks], str(e))

            duration = int(time.time() - start_time)

            # 실패 요약
            failure_summary = self._failures.get_summary()

            # 실패 기록 저장
            if failure_summary["total_failures"] > 0:
                failure_report_path = config.base_path / "data" / "failure_reports" / f"build_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                self._failures.save_to_file(failure_report_path)
                logger.warning(f"Build completed with failures: {failure_summary}")

            # 빌드 로그 저장
            db.log_code_rag_build(
                trigger_type=trigger_type,
                file_count=file_count,
                chunk_count=chunk_count,
                build_duration_sec=duration,
                git_commit_hash=git_commit_hash,
                status="success" if failure_summary["total_failures"] == 0 else "partial"
            )

            logger.info(f"Code RAG build completed: {file_count} files, {chunk_count} chunks, {duration}s")

            return {
                "status": "success",
                "file_count": file_count,
                "chunk_count": chunk_count,
                "duration_sec": duration,
                "failures": failure_summary
            }

        except Exception as e:
            logger.error(f"Code RAG build failed: {e}")
            db.log_code_rag_build(
                trigger_type=trigger_type,
                file_count=0,
                chunk_count=0,
                build_duration_sec=int(time.time() - start_time),
                git_commit_hash=git_commit_hash,
                status="error"
            )
            return {
                "status": "error",
                "message": str(e)
            }

    def _get_files(self, source_path: str) -> Generator[Path, None, None]:
        """파일 목록 수집"""
        source = Path(source_path)

        for pattern in self.include_patterns:
            for file_path in source.glob(pattern):
                if file_path.is_file():
                    relative_path = str(file_path.relative_to(source))
                    excluded = False
                    for exclude in self.exclude_patterns:
                        if fnmatch.fnmatch(relative_path, exclude):
                            excluded = True
                            break
                    if not excluded:
                        yield file_path

    def _process_file(self, file_path: Path, source_path: str) -> List[Dict]:
        """파일 처리 및 청킹"""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception as e:
            logger.warning(f"Cannot read file {file_path}: {e}")
            return []

        relative_path = str(file_path.relative_to(source_path))
        extension = file_path.suffix.lower()

        if extension == ".cs":
            return self._chunk_csharp(content, relative_path)
        elif extension == ".md":
            return self._chunk_markdown(content, relative_path)
        else:
            return self._chunk_generic(content, relative_path)

    def _chunk_csharp(self, content: str, file_path: str) -> List[Dict]:
        """C# 코드 청킹"""
        chunks = []

        # 네임스페이스 추출
        namespace_match = re.search(r'namespace\s+([\w.]+)', content)
        namespace = namespace_match.group(1) if namespace_match else ""

        # 클래스별 청킹
        class_pattern = r'((?:public|private|internal|protected)?\s*(?:static|abstract|sealed|partial)?\s*class\s+(\w+)(?:\s*:\s*[\w,\s<>]+)?\s*\{)'
        class_matches = list(re.finditer(class_pattern, content))

        if class_matches:
            for i, match in enumerate(class_matches):
                class_name = match.group(2)
                start = match.start()

                if i + 1 < len(class_matches):
                    end = class_matches[i + 1].start()
                else:
                    end = len(content)

                class_content = content[start:end].strip()

                # 메서드별 추가 청킹
                method_chunks = self._extract_methods(class_content, file_path, namespace, class_name)
                chunks.extend(method_chunks)

                # 클래스 전체도 추가 (요약용)
                if len(class_content) <= self.chunk_size * 2:
                    base_id = f"cs_{file_path}_{class_name}"
                    chunks.append({
                        "id": self._make_unique_id(base_id),
                        "content": class_content,
                        "metadata": {
                            "type": "code",
                            "language": "csharp",
                            "file_path": file_path,
                            "namespace": namespace,
                            "class_name": class_name,
                            "method_name": ""
                        }
                    })
        else:
            chunks = self._chunk_generic(content, file_path, "code", "csharp")

        return chunks

    def _extract_methods(self, class_content: str, file_path: str,
                         namespace: str, class_name: str) -> List[Dict]:
        """메서드 추출"""
        chunks = []

        method_pattern = r'((?:public|private|protected|internal)?\s*(?:static|virtual|override|async)?\s*[\w<>\[\],\s]+\s+(\w+)\s*\([^)]*\)\s*(?:where\s+[\w\s:,]+)?\s*\{)'
        method_matches = list(re.finditer(method_pattern, class_content))

        for i, match in enumerate(method_matches):
            method_name = match.group(2)

            if method_name in ["if", "for", "foreach", "while", "switch", "catch", "using", "lock"]:
                continue

            start = match.start()

            # 메서드 끝 찾기
            brace_count = 0
            end = start
            in_string = False
            for j, char in enumerate(class_content[start:]):
                if char == '"' and (j == 0 or class_content[start + j - 1] != '\\'):
                    in_string = not in_string
                if not in_string:
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            end = start + j + 1
                            break

            method_content = class_content[start:end].strip()

            if len(method_content) > 50:
                base_id = f"cs_{file_path}_{class_name}_{method_name}"
                chunks.append({
                    "id": self._make_unique_id(base_id),
                    "content": method_content,
                    "metadata": {
                        "type": "code",
                        "language": "csharp",
                        "file_path": file_path,
                        "namespace": namespace,
                        "class_name": class_name,
                        "method_name": method_name
                    }
                })

        return chunks

    def _chunk_markdown(self, content: str, file_path: str) -> List[Dict]:
        """마크다운 문서 청킹"""
        chunks = []
        sections = re.split(r'\n(?=##\s)', content)

        for i, section in enumerate(sections):
            if not section.strip():
                continue

            title_match = re.match(r'##\s*(.+)', section)
            section_title = title_match.group(1).strip() if title_match else f"section_{i}"

            if len(section) > self.chunk_size:
                for j in range(0, len(section), self.chunk_size - self.chunk_overlap):
                    chunk_content = section[j:j + self.chunk_size]
                    base_id = f"md_{file_path}_{i}_{j}"
                    chunks.append({
                        "id": self._make_unique_id(base_id),
                        "content": chunk_content,
                        "metadata": {
                            "type": "document",
                            "file_path": file_path,
                            "section": section_title
                        }
                    })
            else:
                base_id = f"md_{file_path}_{i}"
                chunks.append({
                    "id": self._make_unique_id(base_id),
                    "content": section,
                    "metadata": {
                        "type": "document",
                        "file_path": file_path,
                        "section": section_title
                    }
                })

        return chunks

    def _chunk_generic(self, content: str, file_path: str,
                       doc_type: str = "code", language: str = "") -> List[Dict]:
        """일반 텍스트 청킹"""
        chunks = []

        for i in range(0, len(content), self.chunk_size - self.chunk_overlap):
            chunk_content = content[i:i + self.chunk_size]
            base_id = f"generic_{file_path}_{i}"
            chunks.append({
                "id": self._make_unique_id(base_id),
                "content": chunk_content,
                "metadata": {
                    "type": doc_type,
                    "language": language,
                    "file_path": file_path
                }
            })

        return chunks

    def _load_error_patterns(self) -> List[Dict]:
        """에러 패턴 로드"""
        chunks = []
        pattern_file = config.base_path / "knowledge" / "error_patterns.json"

        if pattern_file.exists():
            import json
            try:
                with open(pattern_file, "r", encoding="utf-8") as f:
                    data = json.load(f)

                for pattern in data.get("patterns", []):
                    content = f"""
에러 패턴: {pattern.get('message_pattern', '')}
카테고리: {pattern.get('category', '')}
모듈: {pattern.get('module', '')}
설명: {pattern.get('description', '')}
일반적인 원인: {', '.join(pattern.get('common_causes', []))}
확인 항목: {', '.join(pattern.get('suggested_checks', []))}
"""
                    chunks.append({
                        "id": f"error_pattern_{pattern.get('id', '')}",
                        "content": content,
                        "metadata": {
                            "type": "error_pattern",
                            "category": pattern.get("category", ""),
                            "module": pattern.get("module", ""),
                            "severity": pattern.get("severity", "")
                        }
                    })

            except Exception as e:
                logger.warning(f"Error loading error patterns: {e}")

        return chunks


    def get_failure_reports(self) -> List[Dict]:
        """저장된 실패 보고서 목록 조회"""
        reports = []
        report_dir = config.base_path / "data" / "failure_reports"

        if report_dir.exists():
            for report_file in sorted(report_dir.glob("build_*.json"), reverse=True):
                try:
                    with open(report_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    reports.append({
                        "filename": report_file.name,
                        "created_at": report_file.name.replace("build_", "").replace(".json", ""),
                        "summary": data.get("summary", {})
                    })
                except Exception as e:
                    logger.warning(f"Error reading report {report_file}: {e}")

        return reports

    def get_failure_report_detail(self, filename: str) -> Optional[Dict]:
        """특정 실패 보고서 상세 조회"""
        report_path = config.base_path / "data" / "failure_reports" / filename

        if not report_path.exists():
            return None

        try:
            with open(report_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error reading report {filename}: {e}")
            return None

    def get_last_failure_report(self) -> Optional[Dict]:
        """마지막 실패 보고서 조회"""
        if self._failures:
            return self._failures.to_dict()
        return None


# 싱글톤 인스턴스
code_rag_builder = CodeRAGBuilder()

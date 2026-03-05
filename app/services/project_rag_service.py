"""프로젝트별 RAG 관리 서비스 - Qdrant 기반"""
import json
from pathlib import Path
from typing import Optional, List, Dict
from datetime import datetime
from loguru import logger
from .qdrant_service import QdrantClientWrapper as QdrantClient
from .code_rag_builder import code_rag_builder

from app.services.llm_service import embedding_function


class ProjectRAGService:
    """프로젝트별 RAG 서비스 관리 (Qdrant)"""

    def __init__(self):
        self.projects_root = Path("workspace/projects")
        self.clients = {}  # 프로젝트별 클라이언트 캐시

    def get_vectordb_config(self, project_id: str) -> Optional[dict]:
        """프로젝트의 VectorDB 설정 로드"""
        config_path = self.projects_root / project_id / "vectordb" / "config.json"
        
        if not config_path.exists():
            logger.warning(f"VectorDB 설정을 찾을 수 없음: {config_path}")
            return None

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"VectorDB 설정 로드 실패: {str(e)}")
            return None

    def get_project_vectordb_client(self, project_id: str) -> Optional[QdrantClient]:
        """프로젝트의 Qdrant 클라이언트 생성/캐시"""
        try:
            # 캐시된 클라이언트 반환
            if project_id in self.clients:
                return self.clients[project_id]

            vectordb_path = self.projects_root / project_id / "vectordb"
            
            if not vectordb_path.exists():
                logger.warning(f"VectorDB 경로를 찾을 수 없음: {vectordb_path}")
                return None

            # 프로젝트별 독립적인 Qdrant 클라이언트
            client = QdrantClient(
                path=str(vectordb_path),
                embedding_function=embedding_function
            )
            
            # 캐시에 저장
            self.clients[project_id] = client
            logger.info(f"Qdrant 클라이언트 생성: {project_id}")
            return client

        except Exception as e:
            logger.error(f"VectorDB 클라이언트 생성 실패 ({project_id}): {str(e)}")
            return None

    async def build_project_rag(self, project_id: str) -> dict:
        """
        프로젝트 RAG 구축
        - MD 파일들을 인덱싱
        - Quadrant에 저장
        """
        try:
            config = self.get_vectordb_config(project_id)
            if not config:
                raise ValueError("VectorDB 설정을 찾을 수 없습니다")

            md_folder = self.projects_root / project_id / "knowledge"

            if not md_folder.exists():
                logger.warning(f"MD 폴더를 찾을 수 없음: {md_folder}")
                return {
                    "status": "warning",
                    "message": "MD 파일이 없습니다",
                    "indexed_documents": 0
                }

            # Quadrant 클라이언트 생성
            client = self.get_project_vectordb_client(project_id)
            if not client:
                raise ValueError("VectorDB 클라이언트를 생성할 수 없습니다")

            collection_name = config.get("collection_name")
            
            # 기존 컬렉션 삭제 후 새로 생성 (재생성 목적)
            try:
                client.delete_collection(collection_name)
            except:
                pass
            
            collection = client.create_collection(
                name=collection_name,
                description=f"Project {project_id} knowledge base"
            )

            # MD 파일 읽기 및 인덱싱
            md_files = list(md_folder.rglob("*.md"))
            indexed_count = 0
            chunk_size = config.get("chunk_size", 1000)
            chunk_overlap = config.get("chunk_overlap", 200)

            for md_file in md_files:
                try:
                    with open(md_file, 'r', encoding='utf-8') as f:
                        content = f.read()

                    # 청킹 처리
                    chunks = self._chunk_text(content, chunk_size, chunk_overlap)

                    for i, chunk in enumerate(chunks):
                        doc_id = f"{md_file.stem}_{i}"
                        metadata = {
                            "source_file": md_file.name,
                            "source_path": str(md_file.relative_to(md_folder)),
                            "chunk_index": i,
                            "project_id": project_id,
                            "indexed_at": datetime.now().isoformat()
                        }

                        collection.add(
                            ids=[doc_id],
                            documents=[chunk],
                            metadatas=[metadata]
                        )

                    indexed_count += len(chunks)
                    logger.info(f"MD 파일 인덱싱 완료: {md_file.name} ({len(chunks)} 청크)")

                except Exception as e:
                    logger.error(f"MD 파일 인덱싱 실패 ({md_file}): {str(e)}")
                    continue

            result = {
                "status": "success",
                "message": f"{len(md_files)}개의 MD 파일을 인덱싱했습니다",
                "indexed_files": len(md_files),
                "indexed_documents": indexed_count,
                "collection_name": collection_name,
                "vector_db_type": "qdrant",
                "timestamp": datetime.now().isoformat()
            }

            logger.info(f"프로젝트 RAG 구축 완료: {project_id} - {indexed_count} 문서")

            # ----------------------------------------------------
            # Code RAG Indexing (Source Code)
            # ----------------------------------------------------
            source_path = config.get("source_path")
            if source_path:
                logger.info(f"Code RAG 빌드 시작: {source_path}")
                vectordb_path = self.projects_root / project_id / "vectordb"
                
                code_build_result = code_rag_builder.build(
                    source_path=source_path,
                    trigger_type="project_rebuild",
                    db_path=str(vectordb_path),
                    collection_name=collection_name
                )
                logger.info(f"Code RAG 빌드 결과: {code_build_result}")
                
                result["code_rag_status"] = code_build_result["status"]
                result["code_file_count"] = code_build_result.get("file_count", 0)
            else:
                logger.warning(f"소스 경로 정보가 없어 Code RAG를 건너뜁니다.")

            return result

        except Exception as e:
            logger.error(f"프로젝트 RAG 구축 실패 ({project_id}): {str(e)}")
            raise

    def _chunk_text(self, text: str, chunk_size: int = 1000, 
                   chunk_overlap: int = 200) -> List[str]:
        """텍스트를 청크로 분할"""
        chunks = []
        words = text.split()
        
        current_chunk = []
        current_size = 0

        for word in words:
            current_chunk.append(word)
            current_size += len(word) + 1

            if current_size >= chunk_size:
                chunks.append(' '.join(current_chunk))
                
                # 오버랩 처리
                overlap_words = int(len(current_chunk) * (chunk_overlap / chunk_size))
                current_chunk = current_chunk[-overlap_words:] if overlap_words > 0 else []
                current_size = sum(len(w) + 1 for w in current_chunk)

        if current_chunk:
            chunks.append(' '.join(current_chunk))

        return chunks

    async def search_project_knowledge(self, project_id: str, query: str, 
                                      n_results: int = 5) -> List[Dict]:
        """
        프로젝트 지식 검색
        """
        try:
            config = self.get_vectordb_config(project_id)
            if not config:
                raise ValueError("VectorDB 설정을 찾을 수 없습니다")

            client = self.get_project_vectordb_client(project_id)
            if not client:
                raise ValueError("VectorDB 클라이언트를 생성할 수 없습니다")

            collection_name = config.get("collection_name")
            
            try:
                collection = client.get_collection(collection_name)
            except:
                logger.warning(f"컬렉션을 찾을 수 없음: {collection_name}")
                return []

            # 유사도 검색
            results = collection.search(
                query_text=query,
                limit=n_results
            )

            formatted_results = []
            for result in results:
                formatted_results.append({
                    "id": result.get("id", ""),
                    "content": result.get("content", ""),
                    "similarity": result.get("score", 0),
                    "metadata": result.get("metadata", {})
                })

            logger.info(f"프로젝트 검색 완료: {project_id} - {len(formatted_results)} 결과")
            return formatted_results

        except Exception as e:
            logger.error(f"프로젝트 검색 실패 ({project_id}): {str(e)}")
            return []

    async def clear_project_rag(self, project_id: str) -> dict:
        """프로젝트 RAG 초기화"""
        try:
            config = self.get_vectordb_config(project_id)
            if not config:
                raise ValueError("VectorDB 설정을 �을 수 없습니다")

            client = self.get_project_vectordb_client(project_id)
            if not client:
                raise ValueError("VectorDB 클라이언트를 생성할 수 없습니다")

            collection_name = config.get("collection_name")
            
            try:
                client.delete_collection(collection_name)
                # 클라이언트 캐시 제거
                if project_id in self.clients:
                    del self.clients[project_id]
                
                logger.info(f"프로젝트 RAG 초기화 완료: {project_id}")
                return {
                    "status": "success",
                    "message": "RAG이 초기화되었습니다",
                    "project_id": project_id
                }
            except:
                logger.info(f"초기화할 컬렉션이 없음: {collection_name}")
                return {
                    "status": "success",
                    "message": "초기화할 데이터가 없습니다",
                    "project_id": project_id
                }

        except Exception as e:
            logger.error(f"프로젝트 RAG 초기화 실패 ({project_id}): {str(e)}")
            raise


# 전역 인스턴스
project_rag_service = ProjectRAGService()

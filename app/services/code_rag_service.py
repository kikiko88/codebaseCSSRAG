"""Code RAG 서비스 - Qdrant 기반"""
from typing import List, Dict, Optional
from pathlib import Path
from .qdrant_service import QdrantClientWrapper as QdrantClient
from loguru import logger

from app.core.config import config
from app.services.llm_service import embedding_function


class CodeRAGService:
    """Code RAG 검색 서비스 (Qdrant)"""

    def __init__(self):
        self.rag_config = config.code_rag_config
        self.collection_name = self.rag_config.get("collection_name", "workbot_codebase")
        self.db_path = config.vector_db_path

        # Quadrant 클라이언트 초기화
        self._client = None
        self._collection = None

    def _get_client_for_path(self, db_path: str):
        """특정 경로에 대한 클라이언트 생성"""
        Path(db_path).mkdir(parents=True, exist_ok=True)
        return QdrantClient(
            path=str(db_path),
            embedding_function=embedding_function
        )

    def _get_collection_for_client(self, client, collection_name: str):
        """특정 클라이언트와 컬렉션 이름에 대한 컬렉션 객체 반환"""
        try:
            return client.get_collection(collection_name)
        except Exception:
            # If search is performed on non-existent collection, it might fail or return empty.
            # Here we assume it exists or we return None/Handle it.
            # QdrantWrapper might need create_collection if it doesn't exist, but for search we expect it to exist.
            # Let's try to get it, if it fails, maybe return None.
            # wrapper implementation: valid_client.get_collection() returns a wrapper.
            return client.get_collection(collection_name)

    def _get_client(self):
        """기본 Qdrant 클라이언트 초기화 (Deprecated usage but kept for backward compatibility if any)"""
        if self._client is None:
            self._client = self._get_client_for_path(self.db_path)
            logger.info(f"Qdrant client initialized with path: {self.db_path}")
        return self._client

    def _get_collection(self):
        """기본 컬렉션 가져오기"""
        if self._collection is None:
            client = self._get_client()
            try:
                self._collection = client.get_collection(self.collection_name)
            except Exception:
                self._collection = client.create_collection(
                    name=self.collection_name,
                    description="WorkBot source code and documents"
                )
        return self._collection

    async def search(self, query: str, n_results: int = 5,
                     filter_type: Optional[str] = None,
                     db_path: Optional[str] = None,
                     collection_name: Optional[str] = None) -> List[Dict]:
        """
        코드 검색

        Args:
            query: 검색 쿼리
            n_results: 반환할 결과 수
            filter_type: 필터 타입 (code, document, error_pattern)
            db_path: (Optional) 특정 VectorDB 경로
            collection_name: (Optional) 특정 컬렉션 이름

        Returns:
            검색 결과 리스트
        """
        try:
            if db_path and collection_name:
                client = self._get_client_for_path(db_path)
                collection = self._get_collection_for_client(client, collection_name)
            else:
                collection = self._get_collection()

            # Qdrant 검색 (벡터 유사도 기반)
            results = collection.search(
                query_text=query,
                limit=n_results,
                query_filter={"type": filter_type} if filter_type else None
            )

            # 결과 포맷팅
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "content": result.get("content", ""),
                    "metadata": result.get("metadata", {}),
                    "similarity": result.get("score", 0),
                    "type": result.get("metadata", {}).get("type", "unknown"),
                    "file_path": result.get("metadata", {}).get("file_path", ""),
                    "class_name": result.get("metadata", {}).get("class_name", ""),
                    "method_name": result.get("metadata", {}).get("method_name", "")
                })

            return formatted_results

        except Exception as e:
            logger.error(f"Code RAG search error: {e}")
            return []

    async def search_by_keywords(self, keywords: List[str], n_results: int = 5,
                               db_path: Optional[str] = None, collection_name: Optional[str] = None) -> List[Dict]:
        """키워드 기반 검색"""
        query = " ".join(keywords)
        return await self.search(query, n_results, db_path=db_path, collection_name=collection_name)

    async def search_by_class_method(self, class_name: str, method_name: Optional[str] = None,
                                      n_results: int = 3,
                                      db_path: Optional[str] = None, collection_name: Optional[str] = None) -> List[Dict]:
        """클래스/메서드명으로 검색"""
        query = class_name
        if method_name:
            query = f"{class_name}.{method_name}"
        return await self.search(query, n_results, filter_type="code", db_path=db_path, collection_name=collection_name)

    async def search_error_patterns(self, error_message: str, n_results: int = 3) -> List[Dict]:
        """에러 패턴 검색"""
        return await self.search(error_message, n_results, filter_type="error_pattern")

    async def add_document(self, document_id: str, content: str, metadata: Dict) -> bool:
        """문서 추가"""
        try:
            collection = self._get_collection()
            collection.add(
                ids=[document_id],
                documents=[content],
                metadatas=[metadata]
            )
            return True
        except Exception as e:
            logger.error(f"Error adding document: {e}")
            return False

    async def delete_collection(self) -> bool:
        """컬렉션 삭제"""
        try:
            client = self._get_client()
            client.delete_collection(self.collection_name)
            self._collection = None
            logger.info(f"Collection '{self.collection_name}' deleted")
            return True
        except Exception as e:
            logger.error(f"Error deleting collection: {e}")
            return False

    def get_stats(self) -> Dict:
        """컬렉션 통계"""
        try:
            collection = self._get_collection()
            count = len(collection.get_all())
            return {
                "document_count": count,
                "collection_name": self.collection_name,
                "db_type": "qdrant"
            }
        except Exception as e:
            logger.error(f"Error getting Code RAG stats: {e}")
            return {"document_count": 0, "collection_name": self.collection_name, "db_type": "qdrant"}


# 싱글톤 인스턴스
code_rag_service = CodeRAGService()

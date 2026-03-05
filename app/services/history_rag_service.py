"""History RAG 서비스 - Qdrant 기반"""
from typing import List, Dict, Optional
from pathlib import Path
from .qdrant_service import QdrantClientWrapper as QdrantClient
from loguru import logger

from app.core.config import config
from app.services.llm_service import embedding_function


class HistoryRAGService:
    """History RAG 검색 및 저장 서비스 (Qdrant)"""

    def __init__(self):
        self.rag_config = config.history_rag_config
        self.enabled = self.rag_config.get("enabled", True)
        self.collection_name = self.rag_config.get("collection_name", "workbot_analysis_history")
        self.db_path = config.vector_db_path

        # 검색 설정
        search_config = self.rag_config.get("search", {})
        self.similarity_threshold = search_config.get("similarity_threshold", 0.8)
        self.max_results = search_config.get("max_results", 3)

        # 저장 설정
        storage_config = self.rag_config.get("storage", {})
        self.save_input = storage_config.get("save_input", True)
        self.save_output = storage_config.get("save_output", True)
        self.save_pair = storage_config.get("save_pair", True)

        # Qdrant 클라이언트
        self._client = None
        self._collection = None

    def _get_collection(self):
        """컬렉션 가져오기 (지연 초기화)"""
        if not self.enabled:
            return None

        if self._collection is None:
            Path(self.db_path).mkdir(parents=True, exist_ok=True)
            self._client = QdrantClient(
                path=str(Path(self.db_path) / "history"),
                embedding_function=embedding_function
            )

            try:
                # 기존 컬렉션 가져오기
                self._collection = self._client.get_collection(self.collection_name)
            except:
                # 없으면 생성
                self._collection = self._client.create_collection(
                    name=self.collection_name,
                    description="Analysis history and similar cases"
                )

        return self._collection

    async def search_similar(self, log_text: str) -> List[Dict]:
        """
        유사 과거 케이스 검색

        Args:
            log_text: 검색할 로그 텍스트

        Returns:
            유사 케이스 리스트
        """
        if not self.enabled:
            return []

        try:
            collection = self._get_collection()
            if collection is None:
                return []

            # 유사도 검색
            results = collection.search(
                query_text=log_text,
                limit=self.max_results * 2  # 필터링을 위해 더 많이 가져옴
            )

            # 유사도 필터링 및 포맷팅
            similar_cases = []
            for result in results:
                similarity = result.get("score", 0)

                if similarity >= self.similarity_threshold:
                    metadata = result.get("metadata", {})
                    similar_cases.append({
                        "id": metadata.get("analysis_id", ""),
                        "similarity": round(similarity, 3),
                        "created_at": metadata.get("created_at", ""),
                        "error_types": metadata.get("error_types", "").split(",") if metadata.get("error_types") else [],
                        "summary": result.get("content", "")[:200] + "..." if len(result.get("content", "")) > 200 else result.get("content", ""),
                        "is_resolved": metadata.get("is_resolved"),
                        "usefulness_score": metadata.get("usefulness_score")
                    })

            # 최대 결과 수 제한
            return similar_cases[:self.max_results]

        except Exception as e:
            logger.error(f"History RAG search error: {e}")
            return []

    async def save_analysis(self, analysis_id: str, input_text: str, output_text: str,
                            error_types: List[str], created_at: str,
                            is_resolved: Optional[bool] = None,
                            usefulness_score: Optional[int] = None):
        """
        분석 결과를 History RAG에 저장

        Args:
            analysis_id: 분석 ID
            input_text: 입력 로그
            output_text: 분석 결과
            error_types: 에러 유형 리스트
            created_at: 생성 시간
            is_resolved: 해결 여부
            usefulness_score: 유용성 점수
        """
        if not self.enabled:
            return

        try:
            collection = self._get_collection()
            if collection is None:
                return

            documents = []
            metadatas = []
            ids = []

            common_metadata = {
                "analysis_id": analysis_id,
                "created_at": created_at,
                "error_types": ",".join(error_types),
                "is_resolved": is_resolved,
                "usefulness_score": usefulness_score
            }

            # 입력 로그 저장
            if self.save_input:
                documents.append(input_text)
                metadatas.append({**common_metadata, "type": "input"})
                ids.append(f"hist_input_{analysis_id}")

            # 출력 결과 저장
            if self.save_output:
                documents.append(output_text)
                metadatas.append({**common_metadata, "type": "output"})
                ids.append(f"hist_output_{analysis_id}")

            # 입력-출력 쌍 저장 (검색 최적화용)
            if self.save_pair:
                # 입력과 출력의 요약 결합
                input_summary = input_text[:500] if len(input_text) > 500 else input_text
                output_summary = output_text[:500] if len(output_text) > 500 else output_text
                pair_text = f"입력: {input_summary}\n\n결과: {output_summary}"

                documents.append(pair_text)
                metadatas.append({**common_metadata, "type": "pair"})
                ids.append(f"hist_pair_{analysis_id}")

            if documents:
                for i, doc in enumerate(documents):
                    collection.add(
                        ids=[ids[i]],
                        documents=[doc],
                        metadatas=[metadatas[i]]
                    )
                logger.info(f"Saved analysis {analysis_id} to History RAG ({len(documents)} chunks)")

        except Exception as e:
            logger.error(f"History RAG save error: {e}")

    async def delete_analysis(self, analysis_id: str):
        """분석 이력 삭제"""
        if not self.enabled:
            return

        try:
            collection = self._get_collection()
            if collection is None:
                return

            # 관련 문서 ID들
            ids_to_delete = [
                f"hist_input_{analysis_id}",
                f"hist_output_{analysis_id}",
                f"hist_pair_{analysis_id}"
            ]

            collection.delete(ids=ids_to_delete)
            logger.info(f"Deleted analysis {analysis_id} from History RAG")

        except Exception as e:
            logger.error(f"History RAG delete error: {e}")

    async def update_feedback(self, analysis_id: str, is_resolved: Optional[bool],
                               usefulness_score: Optional[int]):
        """피드백 업데이트 (메타데이터 업데이트)"""
        # ChromaDB는 메타데이터 업데이트를 직접 지원하지 않으므로
        # 삭제 후 재삽입이 필요하지만, 여기서는 DB에서만 관리
        pass

    def get_stats(self) -> Dict:
        """History RAG 통계"""
        if not self.enabled:
            return {"enabled": False, "total_chunks": 0}

        try:
            collection = self._get_collection()
            if collection is None:
                return {"enabled": True, "total_chunks": 0}

            count = collection.count()
            return {
                "enabled": True,
                "total_chunks": count,
                "collection_name": self.collection_name
            }
        except Exception as e:
            logger.error(f"Error getting History RAG stats: {e}")
            return {"enabled": True, "total_chunks": 0}

    async def cleanup(self, max_age_days: Optional[int] = None, analysis_ids_to_delete: List[str] = None):
        """오래된 데이터 정리"""
        deleted_chunks = 0

        if analysis_ids_to_delete:
            for analysis_id in analysis_ids_to_delete:
                await self.delete_analysis(analysis_id)
                deleted_chunks += 3  # input, output, pair

        return deleted_chunks


# 싱글톤 인스턴스
history_rag_service = HistoryRAGService()

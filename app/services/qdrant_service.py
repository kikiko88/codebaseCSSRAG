"""Qdrant 클라이언트 래퍼 - Chroma-like API 제공"""
from typing import List, Dict, Optional, Any
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.http import models
import uuid
from loguru import logger

class QdrantCollectionWrapper:
    def __init__(self, client: QdrantClient, name: str, embedding_function: Any):
        self.client = client
        self.name = name
        self.embedding_function = embedding_function

    def add(self, ids: List[str], documents: List[str], metadatas: List[Dict]):
        """문서 추가 (Chroma API 호환)"""
        try:
            # 임베딩 생성
            embeddings = self.embedding_function(documents)
            
            points = []
            for i in range(len(ids)):
                # Qdrant ID는 UUID 또는 정수여야 함
                try:
                    q_id = str(uuid.UUID(ids[i]))
                except:
                    # UUID가 아니면 문구 해시나 순차 번호 사용 (여기선 일단 문자열 그대로 시도하되 안되면 해시)
                    q_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, ids[i]))

                points.append(models.PointStruct(
                    id=q_id,
                    vector=embeddings[i],
                    payload={
                        **metadatas[i],
                        "content": documents[i],
                        "original_id": ids[i]
                    }
                ))
            
            self.client.upsert(
                collection_name=self.name,
                points=points
            )
        except Exception as e:
            logger.error(f"Qdrant add error: {e}")
            raise

    def search(self, query_text: str, limit: int = 5, query_filter: Optional[Dict] = None) -> List[Dict]:
        """검색 (Chroma API 호환)"""
        try:
            # 쿼리 임베딩
            query_vector = self.embedding_function([query_text])[0]
            
            # 필터 변환
            q_filter = None
            if query_filter:
                must = []
                for k, v in query_filter.items():
                    must.append(models.FieldCondition(
                        key=k,
                        match=models.MatchValue(value=v)
                    ))
                q_filter = models.Filter(must=must)

            results = self.client.query_points(
                collection_name=self.name,
                query=query_vector,
                limit=limit,
                query_filter=q_filter
            )

            formatted = []
            for res in results.points:
                formatted.append({
                    "id": res.payload.get("original_id", str(res.id)),
                    "content": res.payload.get("content", ""),
                    "score": res.score,
                    "metadata": res.payload
                })
            return formatted
        except Exception as e:
            logger.error(f"Qdrant search error: {e}")
            return []

    def count(self) -> int:
        """문서 수 확인"""
        try:
            return self.client.count(self.name).count
        except:
            return 0

    def get_all(self) -> List[str]:
        """모든 ID 가져오기 (통계용)"""
        try:
            # Scroll을 통해 모든 포인트 가져옴 (최대 10000개 제한)
            results, _ = self.client.scroll(
                collection_name=self.name,
                limit=10000,
                with_payload=False,
                with_vectors=False
            )
            return [str(r.id) for r in results]
        except:
            return []

    def delete(self, ids: List[str]):
        """문서 삭제"""
        try:
            q_ids = []
            for id_ in ids:
                try:
                    q_ids.append(str(uuid.UUID(id_)))
                except:
                    q_ids.append(str(uuid.uuid5(uuid.NAMESPACE_DNS, id_)))
            
            self.client.delete(
                collection_name=self.name,
                points_selector=models.PointIdsList(points=q_ids)
            )
        except Exception as e:
            logger.error(f"Qdrant delete error: {e}")

class QdrantClientWrapper:
    def __init__(self, path: str, embedding_function: Any):
        # path가 디렉토리인지 확인하고 qdrant_data 서브디렉토리 지원
        p = Path(path)
        if (p / "qdrant_data").exists():
            self.client = QdrantClient(path=str(p / "qdrant_data"))
        else:
            self.client = QdrantClient(path=str(p))
            
        self.embedding_function = embedding_function

    def get_collection(self, name: str) -> QdrantCollectionWrapper:
        """기존 컬렉션 가져오기"""
        # 존재 여부 확인 없이 래퍼 반환 (search 시점에 에러 핸들링)
        return QdrantCollectionWrapper(self.client, name, self.embedding_function)

    def create_collection(self, name: str, description: str = ""):
        """새 컬렉션 생성"""
        # 임베딩 차원 확인 (첫 번째 호출 시)
        test_vec = self.embedding_function(["test"])[0]
        vector_size = len(test_vec)
        
        self.client.recreate_collection(
            collection_name=name,
            vectors_config=models.VectorParams(
                size=vector_size, 
                distance=models.Distance.COSINE
            )
        )
        return QdrantCollectionWrapper(self.client, name, self.embedding_function)

    def delete_collection(self, name: str):
        """컬렉션 삭제"""
        try:
            self.client.delete_collection(name)
        except:
            pass

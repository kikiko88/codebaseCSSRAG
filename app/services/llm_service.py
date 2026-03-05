"""LLM 서비스 (Ollama)"""
import httpx
import asyncio
from typing import Optional, List, Dict, Any
from loguru import logger

from app.core.config import config


class OllamaService:
    """Ollama LLM 서비스 - 동시 요청 큐 지원"""

    def __init__(self):
        ollama_config = config.ollama_config
        self.base_url = ollama_config.get("base_url", "http://localhost:11434")
        self.model = ollama_config.get("model", "gemma3:12b")
        self.options = ollama_config.get("options", {})
        self.timeout = config._llm_config.get("llm", {}).get("rate_limit", {}).get("timeout_seconds", 120)
        
        # 동시 요청 방지를 위한 Lock
        self._lock = asyncio.Lock()
        self._queue_count = 0

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """텍스트 생성 - 순차 처리"""
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        # Lock 획득 (다른 요청이 처리 중이면 대기)
        async with self._lock:
            self._queue_count += 1
            queue_position = self._queue_count
            
            if queue_position > 1:
                logger.info(f"🔄 Ollama 대기 중... (대기 순서: {queue_position}번째)")
            
            try:
                logger.info(f"🚀 Ollama 요청 시작 (순서: {queue_position})")
                
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.base_url}/api/chat",
                        json={
                            "model": self.model,
                            "messages": messages,
                            "stream": False,
                            "options": self.options
                        }
                    )
                    response.raise_for_status()
                    result = response.json()
                    
                    logger.info(f"✅ Ollama 응답 완료 (순서: {queue_position})")
                    return result.get("message", {}).get("content", "")

            except httpx.TimeoutException:
                logger.error(f"❌ Ollama 타임아웃 (순서: {queue_position})")
                raise Exception("LLM 요청 시간 초과")
            except httpx.HTTPStatusError as e:
                logger.error(f"❌ Ollama HTTP 오류 (순서: {queue_position}): {e}")
                raise Exception(f"LLM 서비스 오류: {e.response.status_code}")
            except Exception as e:
                logger.error(f"❌ Ollama 오류 (순서: {queue_position}): {e}")
                raise Exception(f"LLM 서비스 오류: {str(e)}")
            finally:
                self._queue_count -= 1

    async def check_health(self) -> bool:
        """Ollama 서비스 상태 확인"""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False



class LMStudioService:
    """LM Studio LLM 서비스 (OpenAI 호환 API) - 동시 요청 큐 지원"""

    def __init__(self):
        lm_config = config.lmstudio_config
        self.base_url = lm_config.get("base_url", "http://localhost:1234/v1")
        self.model = lm_config.get("model", "gemma-2-9b-it")
        self.max_tokens = lm_config.get("options", {}).get("max_tokens", 4096)
        # Using rate limit timeout from general LLM config as fallback
        self.timeout = config._llm_config.get("llm", {}).get("rate_limit", {}).get("timeout_seconds", 120)
        
        # 동시 요청 방지를 위한 Lock
        self._lock = asyncio.Lock()
        self._queue_count = 0

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """텍스트 생성 (OpenAI API Format) - 순차 처리"""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Lock 획득 (다른 요청이 처리 중이면 대기)
        async with self._lock:
            self._queue_count += 1
            queue_position = self._queue_count
            
            if queue_position > 1:
                logger.info(f"🔄 LM Studio 대기 중... (대기 순서: {queue_position}번째)")
            
            try:
                logger.info(f"🚀 LM Studio 요청 시작 (순서: {queue_position})")
                
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        f"{self.base_url}/chat/completions",
                        json={
                            "model": self.model,
                            "messages": messages,
                            "max_tokens": self.max_tokens,
                            "stream": False
                        }
                    )
                    response.raise_for_status()
                    result = response.json()
                    
                    logger.info(f"✅ LM Studio 응답 완료 (순서: {queue_position})")
                    return result.get("choices", [])[0].get("message", {}).get("content", "")

            except httpx.TimeoutException:
                logger.error(f"❌ LM Studio 타임아웃 (순서: {queue_position})")
                raise Exception("LLM 요청 시간 초과")
            except Exception as e:
                logger.error(f"❌ LM Studio 오류 (순서: {queue_position}): {e}")
                raise Exception(f"LLM 서비스 오류: {str(e)}")
            finally:
                self._queue_count -= 1

    async def check_health(self) -> bool:
        """LM Studio 서비스 상태 확인 (Models endpoint 확인)"""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/models")
                return response.status_code == 200
        except Exception:
            return False



class HuggingFaceEmbedding:
    """HuggingFace Local Embedding Service"""

    def __init__(self):
        embed_config = config.embedding_config
        self.model_name = embed_config.get("model", "Snowflake/snowflake-arctic-embed-l-v2.0")
        self.device = embed_config.get("device", "cuda")
        self.options = embed_config.get("options", {})
        
        # Load model using sentence-transformers
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name, device=self.device)
            logger.info(f"Loaded HuggingFace model: {self.model_name} on {self.device}")
        except ImportError:
            logger.error("sentence-transformers not installed. Please install: pip install sentence-transformers")
            raise
        except Exception as e:
            logger.error(f"Failed to load HuggingFace model: {e}")
            raise

    async def embed(self, text: str) -> List[float]:
        """단일 텍스트 임베딩"""
        return await asyncio.to_thread(self._embed_sync, text)

    def _embed_sync(self, text: str) -> List[float]:
        embeddings = self.model.encode([text], normalize_embeddings=True)
        return embeddings[0].tolist()

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """배치 임베딩"""
        batch_size = self.options.get("batch_size", 32)
        return await asyncio.to_thread(self._embed_batch_sync, texts, batch_size)
    
    def _embed_batch_sync(self, texts: List[str], batch_size: int) -> List[List[float]]:
        embeddings = self.model.encode(texts, batch_size=batch_size, normalize_embeddings=True)
        return embeddings.tolist()
        
    def embed_sync(self, text: str) -> List[float]:
        """동기 임베딩"""
        return self._embed_sync(text)


class EmbeddingFunctionWrapper:
    """Wrapper for ChromaDB/Qdrant to use unified embedding service interface"""
    def __init__(self, service):
        self.service = service
    
    def __call__(self, input: List[str]) -> List[List[float]]:
        # Check if service has sync batch method
        if hasattr(self.service, '_embed_batch_sync'):
             # HuggingFace style (optimized batch)
             batch_size = 64
             return self.service._embed_batch_sync(input, batch_size)
        elif hasattr(self.service, 'embed_sync'):
             # Ollama style (loop)
             return [self.service.embed_sync(text) for text in input]
        else:
             # Fallback
             return []


class OllamaEmbedding:
    """Ollama 임베딩 서비스"""

    def __init__(self):
        embed_config = config.embedding_config
        self.base_url = embed_config.get("base_url", "http://localhost:11434")
        self.model = embed_config.get("model", "snowflake-arctic-embed")

    async def embed(self, text: str) -> List[float]:
        """단일 텍스트 임베딩"""
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    f"{self.base_url}/api/embeddings",
                    json={
                        "model": self.model,
                        "prompt": text
                    }
                )
                response.raise_for_status()
                result = response.json()
                return result.get("embedding", [])

        except Exception as e:
            logger.error(f"Embedding error: {e}")
            raise Exception(f"임베딩 서비스 오류: {str(e)}")

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """배치 임베딩"""
        embeddings = []
        for text in texts:
            embedding = await self.embed(text)
            embeddings.append(embedding)
        return embeddings

    def embed_sync(self, text: str) -> List[float]:
        """동기 임베딩 (ChromaDB용)"""
        import httpx as sync_httpx

        try:
            with sync_httpx.Client(timeout=30) as client:
                response = client.post(
                    f"{self.base_url}/api/embeddings",
                    json={
                        "model": self.model,
                        "prompt": text
                    }
                )
                response.raise_for_status()
                result = response.json()
                return result.get("embedding", [])

        except Exception as e:
            logger.error(f"Embedding error: {e}")
            raise Exception(f"임베딩 서비스 오류: {str(e)}")


class OllamaEmbeddingFunction:
    """ChromaDB용 임베딩 함수"""

    def __init__(self):
        embed_config = config.embedding_config
        self.base_url = embed_config.get("base_url", "http://localhost:11434")
        self.model = embed_config.get("model", "snowflake-arctic-embed")
        self.name = "ollama-embedding"
        self.max_retries = 3
        self.retry_delay = 2  # seconds

    def _embed_single(self, text: str) -> List[float]:
        """단일 텍스트 임베딩 (재시도 포함)"""
        import httpx as sync_httpx
        import time

        # 텍스트 길이 제한 (너무 긴 텍스트는 잘라냄)
        if len(text) > 8000:
            text = text[:8000]

        for attempt in range(self.max_retries):
            try:
                with sync_httpx.Client(timeout=60) as client:
                    response = client.post(
                        f"{self.base_url}/api/embeddings",
                        json={
                            "model": self.model,
                            "prompt": text
                        }
                    )
                    response.raise_for_status()
                    result = response.json()
                    return result.get("embedding", [])
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                else:
                    logger.warning(f"Embedding failed after {self.max_retries} attempts: {str(e)[:100]}")
                    return [0.0] * 1024  # fallback

        return [0.0] * 1024

    def __call__(self, input: List[str]) -> List[List[float]]:
        """ChromaDB가 호출하는 임베딩 함수"""
        embeddings = []
        for text in input:
            embedding = self._embed_single(text)
            embeddings.append(embedding)
        return embeddings


# 싱글톤 인스턴스
# 싱글톤 인스턴스 생성 (설정에 따라 분기 처리)
provider = config.llm_provider

if provider == "lmstudio":
    logger.info("Using LLM Provider: LM Studio")
    llm_service = LMStudioService()
    # Note: If reusing Ollama embeddings with LM Studio LLM is intended, keep OllamaEmbeddingFunction.
    # Assuming full switch for now, but often people mix them. 
    # Let's check config.llm_config['embedding']['provider'] specifically if we want robust mixing.
    # The config.py 'embedding_config' pulls from llm.embedding, not llm.lmstudio.
    
    # If config says embedding provider is ollama, use ollama embedding.
    embed_prov = config.embedding_config.get("provider", "ollama")
    if embed_prov == "lmstudio_embedding_NOT_YET_CONFIGURED": 
        # Placeholder logic if we wanted purely LM Studio embeddings
        # But commonly we might stick to Ollama for embeddings or use local HuggingFace.
        # For this request, I'll assume we stick to Ollama embeddings unless explicitly changed,
        # OR if we want to add LM Studio embedding support, we need to map it.
        # Let's stick to OllamaEmbeddingFunction as default safe choice unless specifically asked to switch embedding too.
        # However, user asked for "LM Studio connection and code", implying potential use.
        # I will create a factory-like selection for embedding too if needed, but current yaml has 'ollama' under embedding.
        pass
        
    # Defaulting to Ollama for embeddings as per current yaml structure unless we change yaml.
    # But let's instantiate standard services.
else:
    logger.info("Using LLM Provider: Ollama")
    llm_service = OllamaService()

# Embedding Service Init
embed_provider = config.embedding_config.get("provider", "ollama")

if embed_provider == "huggingface":
    logger.info("Using Embedding Provider: HuggingFace Local")
    embedding_service = HuggingFaceEmbedding()
    embedding_function = EmbeddingFunctionWrapper(embedding_service)
else:
    logger.info("Using Embedding Provider: Ollama")
    embedding_service = OllamaEmbedding()
    embedding_function = OllamaEmbeddingFunction()

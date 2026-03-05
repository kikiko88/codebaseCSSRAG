"""메인 분석 서비스"""
import uuid
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
from loguru import logger

from app.core.config import config
from app.filters.input_filter import input_filter
from app.filters.output_filter import output_filter
from app.services.log_parser import log_parser, ParsedLog
from app.services.llm_service import llm_service
from app.services.code_rag_service import code_rag_service
from app.services.history_rag_service import history_rag_service
from app.services.project_manager import project_manager
from app.services.database import db
import glob


class AnalyzerService:
    """로그 분석 서비스"""

    def __init__(self):
        self.system_prompt = config.system_prompt

    async def analyze(self, log_text: str, client_ip: Optional[str] = None) -> Dict:
        """
        로그 분석 수행

        Args:
            log_text: 분석할 로그 텍스트
            client_ip: 클라이언트 IP

        Returns:
            분석 결과
        """
        start_time = time.time()
        analysis_id = str(uuid.uuid4())[:8]


        # 0. Active Project Check
        active_project = project_manager.get_active_project()
        if not active_project:
            return {
                "status": "error",
                "message": "No active project selected. Please activate a project first.",
                "code": "NO_ACTIVE_PROJECT"
            }

        # 1. 입력 검증 및 전처리
        is_valid, processed_text, error_message = input_filter.validate_and_process(log_text)
        if not is_valid:
            return {
                "status": "error",
                "message": error_message,
                "code": "INVALID_INPUT"
            }

        # 2. 로그 파싱
        parsed_log = log_parser.parse(processed_text)
        logger.info(f"Parsed log - errors: {len(parsed_log.error_messages)}, "
                   f"classes: {len(parsed_log.classes)}, methods: {len(parsed_log.methods)}")

        # 3. Code RAG 검색 (Context-Aware)
        # Active Project의 VectorDB 설정 사용
        vectordb_path = active_project.get("vectordb_path")
        collection_name = active_project.get("vectordb_collection")
        
        code_rag_results = await self._search_code_rag(parsed_log, vectordb_path, collection_name)
        code_rag_docs_used = len(code_rag_results)

        # 4. History RAG 검색
        similar_cases = await history_rag_service.search_similar(processed_text)
        history_rag_docs_used = len(similar_cases)

        # 5. Addon Files Context (Additional Context from project/addon folder)
        addon_context = self._load_addon_context(active_project.get("addon_path"))

        # 6. LLM 프롬프트 구성
        prompt = self._build_prompt(processed_text, parsed_log, code_rag_results, similar_cases, addon_context)

        # 7. LLM 호출
        try:
            llm_response = await llm_service.generate(prompt, self.system_prompt)
        except Exception as e:
            logger.error(f"LLM error: {e}")
            return {
                "status": "error",
                "message": f"LLM 분석 오류: {str(e)}",
                "code": "LLM_ERROR"
            }

        # 7. 출력 검증
        _, processed_output, _ = output_filter.validate_and_process(llm_response)

        # 8. 처리 시간 계산
        processing_time_ms = int((time.time() - start_time) * 1000)

        # 9. 결과 저장 (DB + History RAG)
        created_at = datetime.now().isoformat()

        # DB 저장
        db.save_analysis({
            "id": analysis_id,
            "client_ip": client_ip,
            "input_hash": parsed_log.input_hash,
            "input_text": processed_text,
            "output_text": processed_output,
            "error_types": parsed_log.error_types,
            "keywords": parsed_log.keywords,
            "modules": parsed_log.modules,
            "error_count": len(parsed_log.error_messages),
            "processing_time_ms": processing_time_ms,
            "code_rag_docs_used": code_rag_docs_used,
            "history_rag_docs_used": history_rag_docs_used,
            "similar_case_ids": [c["id"] for c in similar_cases],
            "status": "success"
        })

        # History RAG 저장
        await history_rag_service.save_analysis(
            analysis_id=analysis_id,
            input_text=processed_text,
            output_text=processed_output,
            error_types=parsed_log.error_types,
            created_at=created_at
        )

        # 10. 응답 구성
        return {
            "status": "success",
            "analysis_id": analysis_id,
            "analysis": {
                "raw_response": processed_output,
                "similar_cases": similar_cases
            },
            "metadata": {
                "processing_time_ms": processing_time_ms,
                "code_rag_docs_used": code_rag_docs_used,
                "history_rag_docs_used": history_rag_docs_used
            }
        }

    async def _search_code_rag(self, parsed_log: ParsedLog, db_path: str, collection_name: str) -> List[Dict]:
        """Code RAG 검색 (Context-Aware)"""
        results = []

        # 에러 메시지로 검색
        for error_msg in parsed_log.error_messages[:3]:
            search_results = await code_rag_service.search(error_msg, n_results=2, db_path=db_path, collection_name=collection_name)
            results.extend(search_results)

        # 클래스/메서드로 검색
        for class_name in parsed_log.classes[:3]:
            search_results = await code_rag_service.search_by_class_method(class_name, n_results=2, db_path=db_path, collection_name=collection_name)
            results.extend(search_results)

        # 키워드로 검색
        if parsed_log.keywords:
            keyword_results = await code_rag_service.search_by_keywords(parsed_log.keywords[:5], n_results=3, db_path=db_path, collection_name=collection_name)
            results.extend(keyword_results)

        # 중복 제거 및 상위 결과만 반환
        seen = set()
        unique_results = []
        for r in results:
            key = r.get("content", "")[:100]
            if key not in seen:
                seen.add(key)
                unique_results.append(r)

        return unique_results[:10]

    def _load_addon_context(self, addon_path: str) -> str:
        """Addon 폴더 내의 파일들을 로드하여 컨텍스트 텍스트 생성"""
        if not addon_path or not Path(addon_path).exists():
            return ""
        
        context_parts = []
        path = Path(addon_path)
        # txt, md 파일만 로드
        for file_path in path.glob("**/*"):
            if file_path.suffix.lower() in ['.txt', '.md']:
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                        context_parts.append(f"FileName: {file_path.name}\nContent:\n{content}\n")
                except Exception as e:
                    logger.warning(f"Failed to read addon file {file_path}: {e}")
        
        return "\n".join(context_parts)

    def _build_prompt(self, log_text: str, parsed_log: ParsedLog,
                      code_rag_results: List[Dict], similar_cases: List[Dict],
                      addon_context: str = "") -> str:
        """LLM 프롬프트 구성"""
        prompt_parts = []

        # 로그 입력
        prompt_parts.append("## 분석 대상 로그")
        prompt_parts.append("```")
        prompt_parts.append(log_text)
        prompt_parts.append("```")
        prompt_parts.append("")

        # 파싱 정보
        if parsed_log.error_types:
            prompt_parts.append(f"**감지된 에러 유형**: {', '.join(parsed_log.error_types)}")
        if parsed_log.modules:
            prompt_parts.append(f"**관련 모듈**: {', '.join(parsed_log.modules)}")
        if parsed_log.classes:
            prompt_parts.append(f"**관련 클래스**: {', '.join(parsed_log.classes[:5])}")
        prompt_parts.append("")

        # Code RAG 컨텍스트
        if code_rag_results:
            prompt_parts.append("## 관련 소스 코드 및 문서")
            for i, result in enumerate(code_rag_results[:5], 1):
                file_path = result.get("file_path", "")
                class_name = result.get("class_name", "")
                method_name = result.get("method_name", "")
                content = result.get("content", "")[:800]

                location = file_path
                if class_name:
                    location += f" - {class_name}"
                if method_name:
                    location += f".{method_name}"

                prompt_parts.append(f"### 참조 {i}: {location}")
                prompt_parts.append("```")
                prompt_parts.append(content)
                prompt_parts.append("```")
                prompt_parts.append("")

        # History RAG 컨텍스트 (유사 과거 케이스)
        if similar_cases:
            prompt_parts.append("## 유사 과거 분석 케이스")
            for i, case in enumerate(similar_cases, 1):
                prompt_parts.append(f"### 과거 케이스 {i} (유사도: {case['similarity']:.1%})")
                prompt_parts.append(f"- 날짜: {case.get('created_at', 'N/A')}")
                prompt_parts.append(f"- 에러 유형: {', '.join(case.get('error_types', []))}")
                if case.get('is_resolved') is not None:
                    prompt_parts.append(f"- 해결됨: {'예' if case['is_resolved'] else '아니오'}")
                prompt_parts.append(f"- 요약: {case.get('summary', '')}")
                prompt_parts.append("")

        # Addon Context
        if addon_context:
            prompt_parts.append("## Project Addon Context (Additional Documentation)")
            prompt_parts.append("```")
            prompt_parts.append(addon_context)
            prompt_parts.append("```")
            prompt_parts.append("")

        # 분석 요청
        prompt_parts.append("## 요청")
        prompt_parts.append("위 로그를 분석하여 지정된 출력 형식에 맞게 분석 결과를 제공해주세요.")
        prompt_parts.append("활성 프로젝트의 소스 코드와 문서를 참고하여, 에러의 원인과 해결책을 구체적으로 제시해주세요.")
        prompt_parts.append("과거 유사 케이스가 있다면 참고하여 일관된 분석을 제공해주세요.")

        return "\n".join(prompt_parts)


# 싱글톤 인스턴스
analyzer_service = AnalyzerService()

"""출력 검증 필터"""
import re
from typing import Tuple, Optional
from loguru import logger

from app.core.config import config


class OutputFilter:
    """LLM 출력 검증 및 후처리"""

    def __init__(self):
        self.rules = config.output_rules

    def validate_and_process(self, output_text: str) -> Tuple[bool, str, Optional[str]]:
        """
        출력 검증 및 후처리

        Returns:
            (is_valid, processed_text, error_message)
        """
        # 길이 검증
        max_length = self.rules.get("max_length", 15000)

        if len(output_text) > max_length:
            output_text = output_text[:max_length] + "\n\n... (출력이 잘렸습니다)"

        # 금지 콘텐츠 필터링
        blocked_content = self.rules.get("blocked_content", [])
        for blocked in blocked_content:
            # 민감 키워드 패턴 검색 (= 또는 : 다음에 값이 있는 경우)
            pattern = rf"{blocked}\s*[=:]\s*[^\s]+"
            if re.search(pattern, output_text, re.IGNORECASE):
                output_text = re.sub(pattern, f"{blocked}=[FILTERED]", output_text, flags=re.IGNORECASE)
                logger.warning(f"Filtered blocked content: {blocked}")

        # 필수 섹션 검증 (경고만, 실패하지 않음)
        required_sections = self.rules.get("required_sections", [])
        missing_sections = []
        for section in required_sections:
            if section not in output_text:
                missing_sections.append(section)

        if missing_sections:
            logger.warning(f"Missing required sections: {missing_sections}")

        return True, output_text, None

    def extract_sections(self, output_text: str) -> dict:
        """출력에서 섹션별 내용 추출"""
        sections = {
            "timeline": "",
            "scenario": "",
            "errors": "",
            "checklist": "",
            "recommendations": "",
            "similar_cases": ""
        }

        # 간단한 섹션 추출 (마크다운 헤더 기반)
        patterns = {
            "timeline": r"###?\s*1\.\s*타임라인[^\n]*\n(.*?)(?=###?\s*2\.|$)",
            "scenario": r"###?\s*2\.\s*예상[^\n]*\n(.*?)(?=###?\s*3\.|$)",
            "errors": r"###?\s*3\.\s*에러[^\n]*\n(.*?)(?=###?\s*4\.|$)",
            "checklist": r"###?\s*4\.\s*확인[^\n]*\n(.*?)(?=###?\s*5\.|$)",
            "recommendations": r"###?\s*5\.\s*권장[^\n]*\n(.*?)(?=###?\s*6\.|$)",
            "similar_cases": r"###?\s*6\.\s*참고[^\n]*\n(.*?)(?=$)"
        }

        for key, pattern in patterns.items():
            match = re.search(pattern, output_text, re.DOTALL | re.IGNORECASE)
            if match:
                sections[key] = match.group(1).strip()

        return sections


# 싱글톤 인스턴스
output_filter = OutputFilter()

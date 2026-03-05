"""입력 검증 필터"""
import re
from typing import Tuple, Optional
from loguru import logger

from app.core.config import config


class InputFilter:
    """입력 로그 검증 및 전처리"""

    def __init__(self):
        self.rules = config.input_rules

    def validate_and_process(self, log_text: str) -> Tuple[bool, str, Optional[str]]:
        """
        입력 검증 및 전처리

        Returns:
            (is_valid, processed_text, error_message)
        """
        # 길이 검증
        min_length = self.rules.get("min_length", 10)
        max_length = self.rules.get("max_length", 50000)

        if len(log_text) < min_length:
            return False, log_text, f"로그가 너무 짧습니다. (최소 {min_length}자)"

        if len(log_text) > max_length:
            return False, log_text, f"로그가 너무 깁니다. (최대 {max_length}자)"

        # 금지 패턴 검사
        blocked_patterns = self.rules.get("blocked_patterns", [])
        for pattern in blocked_patterns:
            try:
                if re.search(pattern, log_text, re.IGNORECASE):
                    logger.warning(f"Blocked pattern detected: {pattern}")
                    return False, log_text, "민감정보가 포함된 로그입니다. 해당 정보를 제거 후 다시 시도해주세요."
            except re.error:
                continue

        # 필수 패턴 검사 (설정된 경우)
        required_patterns = self.rules.get("required_patterns", [])
        for pattern in required_patterns:
            try:
                if not re.search(pattern, log_text):
                    return False, log_text, f"올바른 로그 형식이 아닙니다."
            except re.error:
                continue

        # 민감정보 마스킹
        processed_text = self._mask_sensitive_info(log_text)

        return True, processed_text, None

    def _mask_sensitive_info(self, text: str) -> str:
        """민감정보 마스킹"""
        masking_patterns = self.rules.get("masking_patterns", [])

        for mask_config in masking_patterns:
            pattern = mask_config.get("pattern")
            replacement = mask_config.get("replacement", "[MASKED]")

            if pattern:
                try:
                    text = re.sub(pattern, replacement, text)
                except re.error as e:
                    logger.warning(f"Invalid masking pattern: {pattern}, error: {e}")

        return text


# 싱글톤 인스턴스
input_filter = InputFilter()

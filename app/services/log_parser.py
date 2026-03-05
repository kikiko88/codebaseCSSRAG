"""로그 파서"""
import re
import hashlib
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from loguru import logger


@dataclass
class LogEntry:
    """파싱된 로그 엔트리"""
    timestamp: Optional[str]
    level: Optional[str]
    module: Optional[str]
    message: str
    raw_line: str


@dataclass
class ParsedLog:
    """파싱된 로그 결과"""
    entries: List[LogEntry]
    error_messages: List[str]
    stack_traces: List[str]
    classes: List[str]
    methods: List[str]
    modules: List[str]
    keywords: List[str]
    error_types: List[str]
    input_hash: str


class LogParser:
    """로그 파서"""

    # 일반적인 로그 패턴들
    LOG_PATTERNS = [
        # 2026-01-23 18:16:42 [ERROR] Module - Message
        r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s*\[?(\w+)\]?\s*(\w+)?\s*[-:]?\s*(.*)",
        # [2026-01-23 18:16:42] ERROR: Message
        r"\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\]\s*(\w+):\s*()(.*)",
        # 18:16:42 ERROR Message
        r"(\d{2}:\d{2}:\d{2})\s+(\w+)\s+()(.*)",
    ]

    # 에러 유형 패턴
    ERROR_TYPE_PATTERNS = {
        "NullReference": [r"Null에.*적용할 수 없", r"NullReferenceException", r"null reference"],
        "KeyNotFound": [r"Map에 key가 없", r"KeyNotFoundException", r"key not found"],
        "RPC": [r"RPC 서버.*사용할 수 없", r"RPC server unavailable"],
        "Browser": [r"브라우저.*찾을 수 없", r"browser not found"],
        "ElementNotFound": [r"Element.*찾을 수 없", r"요소.*찾을 수 없", r"element not found"],
        "Timeout": [r"timeout", r"시간 초과", r"Timeout"],
        "Connection": [r"연결.*실패", r"connection failed", r"Connection refused"],
        "FileNotFound": [r"파일.*찾을 수 없", r"file not found", r"FileNotFoundException"],
    }

    # 스택 트레이스 패턴
    STACK_TRACE_PATTERN = r"at\s+([\w.]+)\.([\w<>]+)\((.*?)\)"

    # C# 클래스/메서드 패턴
    CLASS_PATTERN = r"\b([A-Z][a-zA-Z0-9]*(?:\.[A-Z][a-zA-Z0-9]*)+)\b"
    METHOD_PATTERN = r"\.([A-Z][a-zA-Z0-9]+)\s*\("

    def parse(self, log_text: str) -> ParsedLog:
        """로그 텍스트 파싱"""
        lines = log_text.strip().split("\n")

        entries = []
        error_messages = []
        stack_traces = []
        classes = set()
        methods = set()
        modules = set()
        error_types = set()

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 로그 엔트리 파싱
            entry = self._parse_line(line)
            entries.append(entry)

            # 에러 레벨 체크
            if entry.level and entry.level.upper() in ["ERROR", "FATAL", "CRITICAL"]:
                error_messages.append(entry.message)

            # 모듈 추출
            if entry.module:
                modules.add(entry.module)

            # 스택 트레이스 추출
            stack_match = re.search(self.STACK_TRACE_PATTERN, line)
            if stack_match:
                stack_traces.append(line)
                classes.add(stack_match.group(1))
                methods.add(stack_match.group(2))

            # 클래스/메서드 추출
            for class_match in re.finditer(self.CLASS_PATTERN, line):
                classes.add(class_match.group(1))

            for method_match in re.finditer(self.METHOD_PATTERN, line):
                methods.add(method_match.group(1))

        # 에러 유형 분류
        full_text = log_text.lower()
        for error_type, patterns in self.ERROR_TYPE_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, log_text, re.IGNORECASE):
                    error_types.add(error_type)
                    break

        # 키워드 추출
        keywords = self._extract_keywords(log_text, classes, methods, modules)

        # 입력 해시 생성
        input_hash = hashlib.sha256(log_text.encode()).hexdigest()

        return ParsedLog(
            entries=entries,
            error_messages=list(error_messages),
            stack_traces=list(stack_traces),
            classes=list(classes),
            methods=list(methods),
            modules=list(modules),
            keywords=keywords,
            error_types=list(error_types),
            input_hash=input_hash
        )

    def _parse_line(self, line: str) -> LogEntry:
        """단일 라인 파싱"""
        for pattern in self.LOG_PATTERNS:
            match = re.match(pattern, line)
            if match:
                groups = match.groups()
                return LogEntry(
                    timestamp=groups[0] if len(groups) > 0 else None,
                    level=groups[1] if len(groups) > 1 else None,
                    module=groups[2] if len(groups) > 2 and groups[2] else None,
                    message=groups[3] if len(groups) > 3 else line,
                    raw_line=line
                )

        return LogEntry(
            timestamp=None,
            level=None,
            module=None,
            message=line,
            raw_line=line
        )

    def _extract_keywords(self, text: str, classes: set, methods: set, modules: set) -> List[str]:
        """주요 키워드 추출"""
        keywords = set()

        # 클래스, 메서드, 모듈 추가
        keywords.update(classes)
        keywords.update(methods)
        keywords.update(modules)

        # 에러 메시지에서 주요 단어 추출
        error_keywords = re.findall(r'\b([A-Z][a-zA-Z]+(?:Error|Exception|Failure|Failed))\b', text)
        keywords.update(error_keywords)

        # 파일 경로 추출
        file_paths = re.findall(r'[\w/\\]+\.cs', text)
        for path in file_paths:
            filename = path.split("\\")[-1].split("/")[-1]
            keywords.add(filename.replace(".cs", ""))

        return list(keywords)[:20]  # 최대 20개


# 싱글톤 인스턴스
log_parser = LogParser()

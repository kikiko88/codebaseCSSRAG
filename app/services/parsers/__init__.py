"""파서 팩토리 및 레지스트리"""
from pathlib import Path
from typing import Dict, List, Optional
from loguru import logger

from .base_parser import BaseParser, ParseResult
from .python_parser import PythonParser
from .java_parser import JavaParser
from .javascript_parser import JavaScriptParser


class ParserRegistry:
    """언어별 파서 레지스트리"""
    
    def __init__(self):
        self._parsers: Dict[str, BaseParser] = {}
        self._extension_map: Dict[str, BaseParser] = {}
        self._register_default_parsers()
    
    def _register_default_parsers(self):
        """기본 파서 등록"""
        self.register(PythonParser())
        self.register(JavaParser())
        self.register(JavaScriptParser())
    
    def register(self, parser: BaseParser):
        """파서 등록"""
        self._parsers[parser.language] = parser
        for ext in parser.file_extensions:
            self._extension_map[ext] = parser
        logger.info(f"파서 등록: {parser.language} ({', '.join(parser.file_extensions)})")
    
    def get_parser(self, file_path: Path) -> Optional[BaseParser]:
        """파일 확장자에 맞는 파서 반환"""
        ext = file_path.suffix.lower()
        return self._extension_map.get(ext)
    
    def get_parser_by_language(self, language: str) -> Optional[BaseParser]:
        """언어 이름으로 파서 반환"""
        return self._parsers.get(language)
    
    def can_parse(self, file_path: Path) -> bool:
        """파일을 파싱할 수 있는지 확인"""
        return file_path.suffix.lower() in self._extension_map
    
    def get_supported_extensions(self) -> List[str]:
        """지원하는 모든 파일 확장자 목록"""
        return list(self._extension_map.keys())
    
    def get_supported_languages(self) -> List[str]:
        """지원하는 모든 언어 목록"""
        return list(self._parsers.keys())
    
    def parse(self, file_path: Path) -> Optional[ParseResult]:
        """
        파일을 파싱
        
        Args:
            file_path: 파싱할 파일 경로
            
        Returns:
            ParseResult 또는 None (파서를 찾을 수 없는 경우)
        """
        parser = self.get_parser(file_path)
        if parser is None:
            logger.warning(f"지원하지 않는 파일 형식: {file_path.suffix}")
            return None
        
        try:
            return parser.parse(file_path)
        except Exception as e:
            logger.error(f"파싱 실패 ({file_path}): {str(e)}")
            return None


# 전역 파서 레지스트리
parser_registry = ParserRegistry()

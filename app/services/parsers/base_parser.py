"""언어별 코드 파서 기본 인터페이스"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class ClassInfo:
    """클래스 정보"""
    name: str
    docstring: str
    methods: List['MethodInfo']
    fields: List['FieldInfo'] = None
    
    def __post_init__(self):
        if self.fields is None:
            self.fields = []


@dataclass
class MethodInfo:
    """메서드/함수 정보"""
    name: str
    docstring: str
    parameters: List[str] = None
    return_type: Optional[str] = None
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = []


@dataclass
class FieldInfo:
    """필드/변수 정보"""
    name: str
    type: Optional[str] = None
    value: Optional[str] = None


@dataclass
class ParseResult:
    """파싱 결과"""
    file_path: Path
    language: str
    file_docstring: str
    classes: List[ClassInfo]
    functions: List[MethodInfo]
    imports: List[str]
    
    def __post_init__(self):
        if self.classes is None:
            self.classes = []
        if self.functions is None:
            self.functions = []
        if self.imports is None:
            self.imports = []


class BaseParser(ABC):
    """언어별 파서 기본 클래스"""
    
    @property
    @abstractmethod
    def language(self) -> str:
        """지원하는 언어 이름"""
        pass
    
    @property
    @abstractmethod
    def file_extensions(self) -> List[str]:
        """지원하는 파일 확장자 목록"""
        pass
    
    @abstractmethod
    def parse(self, file_path: Path) -> ParseResult:
        """
        파일을 파싱하여 구조 정보 추출
        
        Args:
            file_path: 파싱할 파일 경로
            
        Returns:
            ParseResult: 파싱 결과
        """
        pass
    
    def can_parse(self, file_path: Path) -> bool:
        """파일을 파싱할 수 있는지 확인"""
        return file_path.suffix in self.file_extensions

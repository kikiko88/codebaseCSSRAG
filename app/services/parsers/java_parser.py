"""Java 코드 파서"""
from pathlib import Path
from typing import List
from loguru import logger

from .base_parser import BaseParser, ParseResult, ClassInfo, MethodInfo, FieldInfo

try:
    import javalang
    JAVALANG_AVAILABLE = True
except ImportError:
    JAVALANG_AVAILABLE = False
    logger.warning("javalang 라이브러리가 설치되지 않았습니다. Java 파싱을 사용할 수 없습니다.")


class JavaParser(BaseParser):
    """Java 파일 파서"""
    
    @property
    def language(self) -> str:
        return "Java"
    
    @property
    def file_extensions(self) -> List[str]:
        return [".java"]
    
    def parse(self, file_path: Path) -> ParseResult:
        """Java 파일 파싱"""
        if not JAVALANG_AVAILABLE:
            raise ImportError("javalang 라이브러리가 필요합니다: pip install javalang")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            tree = javalang.parse.parse(code)
            
            # 클래스 및 인터페이스 추출
            classes = []
            imports = []
            
            # Import 추출
            if tree.imports:
                for imp in tree.imports:
                    imports.append(imp.path)
            
            # 패키지 선언에서 파일 docstring 추출 (주석)
            file_docstring = ""
            if tree.package:
                file_docstring = f"Package: {tree.package.name}"
            
            # 클래스 추출
            for path, node in tree.filter(javalang.tree.ClassDeclaration):
                class_info = self._parse_class(node)
                classes.append(class_info)
            
            # 인터페이스도 클래스로 처리
            for path, node in tree.filter(javalang.tree.InterfaceDeclaration):
                class_info = self._parse_interface(node)
                classes.append(class_info)
            
            return ParseResult(
                file_path=file_path,
                language=self.language,
                file_docstring=file_docstring,
                classes=classes,
                functions=[],  # Java는 모든 메서드가 클래스 내부
                imports=imports
            )
            
        except Exception as e:
            logger.error(f"Java 파일 파싱 실패 ({file_path}): {str(e)}")
            raise
    
    def _parse_class(self, node: javalang.tree.ClassDeclaration) -> ClassInfo:
        """클래스 노드 파싱"""
        methods = []
        fields = []
        
        # 메서드 추출
        for method in node.methods:
            method_info = self._parse_method(method)
            methods.append(method_info)
        
        # 필드 추출
        for field in node.fields:
            for declarator in field.declarators:
                field_info = FieldInfo(
                    name=declarator.name,
                    type=field.type.name if hasattr(field.type, 'name') else str(field.type)
                )
                fields.append(field_info)
        
        # Javadoc 추출
        docstring = node.documentation or "N/A"
        
        return ClassInfo(
            name=node.name,
            docstring=docstring,
            methods=methods,
            fields=fields
        )
    
    def _parse_interface(self, node: javalang.tree.InterfaceDeclaration) -> ClassInfo:
        """인터페이스 노드 파싱"""
        methods = []
        
        for method in node.methods:
            method_info = self._parse_method(method)
            methods.append(method_info)
        
        docstring = node.documentation or "N/A"
        
        return ClassInfo(
            name=f"{node.name} (Interface)",
            docstring=docstring,
            methods=methods,
            fields=[]
        )
    
    def _parse_method(self, node: javalang.tree.MethodDeclaration) -> MethodInfo:
        """메서드 노드 파싱"""
        parameters = []
        
        if node.parameters:
            for param in node.parameters:
                param_type = param.type.name if hasattr(param.type, 'name') else str(param.type)
                parameters.append(f"{param.name}: {param_type}")
        
        return_type = None
        if node.return_type:
            return_type = node.return_type.name if hasattr(node.return_type, 'name') else str(node.return_type)
        
        docstring = node.documentation or "N/A"
        
        return MethodInfo(
            name=node.name,
            docstring=docstring,
            parameters=parameters,
            return_type=return_type
        )

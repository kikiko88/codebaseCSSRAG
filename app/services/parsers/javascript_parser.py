"""JavaScript 코드 파서"""
from pathlib import Path
from typing import List
from loguru import logger

from .base_parser import BaseParser, ParseResult, ClassInfo, MethodInfo, FieldInfo

try:
    import esprima
    ESPRIMA_AVAILABLE = True
except ImportError:
    ESPRIMA_AVAILABLE = False
    logger.warning("esprima 라이브러리가 설치되지 않았습니다. JavaScript 파싱을 사용할 수 없습니다.")


class JavaScriptParser(BaseParser):
    """JavaScript 파일 파서"""
    
    @property
    def language(self) -> str:
        return "JavaScript"
    
    @property
    def file_extensions(self) -> List[str]:
        return [".js", ".jsx"]
    
    def parse(self, file_path: Path) -> ParseResult:
        """JavaScript 파일 파싱"""
        if not ESPRIMA_AVAILABLE:
            raise ImportError("esprima 라이브러리가 필요합니다: pip install esprima")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            # JSX 지원을 위해 jsx=True 옵션 사용
            tree = esprima.parseModule(code, options={'jsx': True, 'tolerant': True})
            
            classes = []
            functions = []
            imports = []
            
            # AST 순회
            for node in tree.body:
                if node.type == 'ImportDeclaration':
                    # import 문 추출
                    if hasattr(node, 'source') and node.source:
                        imports.append(node.source.value)
                
                elif node.type == 'ClassDeclaration':
                    # 클래스 추출
                    class_info = self._parse_class(node)
                    classes.append(class_info)
                
                elif node.type == 'FunctionDeclaration':
                    # 함수 추출
                    func_info = self._parse_function(node)
                    functions.append(func_info)
                
                elif node.type == 'VariableDeclaration':
                    # const/let/var로 선언된 함수 추출
                    for declarator in node.declarations:
                        if declarator.init and declarator.init.type in ['FunctionExpression', 'ArrowFunctionExpression']:
                            func_info = self._parse_function_expression(declarator)
                            functions.append(func_info)
                
                elif node.type == 'ExportNamedDeclaration':
                    # export된 선언 처리
                    if node.declaration:
                        if node.declaration.type == 'ClassDeclaration':
                            class_info = self._parse_class(node.declaration)
                            classes.append(class_info)
                        elif node.declaration.type == 'FunctionDeclaration':
                            func_info = self._parse_function(node.declaration)
                            functions.append(func_info)
            
            file_docstring = f"JavaScript module: {file_path.name}"
            
            return ParseResult(
                file_path=file_path,
                language=self.language,
                file_docstring=file_docstring,
                classes=classes,
                functions=functions,
                imports=imports
            )
            
        except Exception as e:
            logger.error(f"JavaScript 파일 파싱 실패 ({file_path}): {str(e)}")
            raise
    
    def _parse_class(self, node) -> ClassInfo:
        """클래스 노드 파싱"""
        methods = []
        fields = []
        
        class_name = node.id.name if hasattr(node, 'id') and node.id else "Anonymous"
        
        if hasattr(node, 'body') and hasattr(node.body, 'body'):
            for item in node.body.body:
                if item.type == 'MethodDefinition':
                    method_info = self._parse_method(item)
                    methods.append(method_info)
                elif item.type == 'PropertyDefinition':
                    field_name = item.key.name if hasattr(item.key, 'name') else str(item.key)
                    fields.append(FieldInfo(name=field_name))
        
        return ClassInfo(
            name=class_name,
            docstring="JavaScript class",
            methods=methods,
            fields=fields
        )
    
    def _parse_method(self, node) -> MethodInfo:
        """메서드 노드 파싱"""
        method_name = node.key.name if hasattr(node.key, 'name') else str(node.key)
        
        parameters = []
        if hasattr(node, 'value') and hasattr(node.value, 'params'):
            for param in node.value.params:
                if hasattr(param, 'name'):
                    parameters.append(param.name)
                elif param.type == 'Identifier':
                    parameters.append(param.name)
        
        return MethodInfo(
            name=method_name,
            docstring="Method",
            parameters=parameters
        )
    
    def _parse_function(self, node) -> MethodInfo:
        """함수 선언 파싱"""
        func_name = node.id.name if hasattr(node, 'id') and node.id else "anonymous"
        
        parameters = []
        if hasattr(node, 'params'):
            for param in node.params:
                if hasattr(param, 'name'):
                    parameters.append(param.name)
        
        return MethodInfo(
            name=func_name,
            docstring="Function",
            parameters=parameters
        )
    
    def _parse_function_expression(self, declarator) -> MethodInfo:
        """함수 표현식 파싱"""
        func_name = declarator.id.name if hasattr(declarator, 'id') and declarator.id else "anonymous"
        
        parameters = []
        if hasattr(declarator.init, 'params'):
            for param in declarator.init.params:
                if hasattr(param, 'name'):
                    parameters.append(param.name)
        
        return MethodInfo(
            name=func_name,
            docstring="Function",
            parameters=parameters
        )

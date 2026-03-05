"""Python 코드 파서"""
import ast
from pathlib import Path
from typing import List
from loguru import logger

from .base_parser import BaseParser, ParseResult, ClassInfo, MethodInfo, FieldInfo


class PythonParser(BaseParser):
    """Python 파일 파서"""
    
    @property
    def language(self) -> str:
        return "Python"
    
    @property
    def file_extensions(self) -> List[str]:
        return [".py"]
    
    def parse(self, file_path: Path) -> ParseResult:
        """Python 파일 파싱"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            tree = ast.parse(code)
            
            # 파일 전체 docstring
            file_docstring = ast.get_docstring(tree) or ""
            
            # 클래스 및 함수 추출
            classes = []
            functions = []
            imports = set()
            
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module)
                elif isinstance(node, ast.ClassDef):
                    class_info = self._parse_class(node)
                    classes.append(class_info)
                elif isinstance(node, ast.FunctionDef) and node.col_offset == 0:
                    func_info = self._parse_function(node)
                    functions.append(func_info)
            
            return ParseResult(
                file_path=file_path,
                language=self.language,
                file_docstring=file_docstring,
                classes=classes,
                functions=functions,
                imports=sorted(list(imports))
            )
            
        except Exception as e:
            logger.error(f"Python 파일 파싱 실패 ({file_path}): {str(e)}")
            raise
    
    def _parse_class(self, node: ast.ClassDef) -> ClassInfo:
        """클래스 노드 파싱"""
        methods = []
        fields = []
        
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                method_info = self._parse_function(item)
                methods.append(method_info)
            elif isinstance(item, ast.AnnAssign):
                # 타입 힌트가 있는 필드
                if isinstance(item.target, ast.Name):
                    field_type = ast.unparse(item.annotation) if item.annotation else None
                    fields.append(FieldInfo(
                        name=item.target.id,
                        type=field_type
                    ))
        
        return ClassInfo(
            name=node.name,
            docstring=ast.get_docstring(node) or "N/A",
            methods=methods,
            fields=fields
        )
    
    def _parse_function(self, node: ast.FunctionDef) -> MethodInfo:
        """함수/메서드 노드 파싱"""
        parameters = []
        for arg in node.args.args:
            param_name = arg.arg
            if arg.annotation:
                param_type = ast.unparse(arg.annotation)
                parameters.append(f"{param_name}: {param_type}")
            else:
                parameters.append(param_name)
        
        return_type = None
        if node.returns:
            return_type = ast.unparse(node.returns)
        
        return MethodInfo(
            name=node.name,
            docstring=ast.get_docstring(node) or "N/A",
            parameters=parameters,
            return_type=return_type
        )

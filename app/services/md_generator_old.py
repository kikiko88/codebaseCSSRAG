"""MD 문서 생성 및 관리 서비스"""
import json
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from loguru import logger
import ast


class MDGenerator:
    """코드를 분석하여 MD 문서 자동 생성"""

    def __init__(self):
        self.template = self._get_md_template()

    def _get_md_template(self) -> str:
        """MD 기본 템플릿"""
        return """# {title}

## 📋 개요
{summary}

## 🎯 역할 및 책임
{role}

## 🔄 주요 흐름
{main_flow}

## 📝 구조
{structure}

## 🔗 의존성
{dependencies}

## 📚 관련 함수/메서드
{methods}

## 💡 사용 예시
{usage}

## ⚠️ 주의사항
{warnings}

## 📌 마지막 수정
- 생성일: {created_date}
- 마지막 수정: {updated_date}
"""

    async def generate_md_for_project(self, project_folder: Path, md_output_folder: Path) -> int:
        """
        프로젝트의 모든 Python 파일을 분석하여 MD 생성
        """
        try:
            md_count = 0
            # Check for 'backup' folder first (new structure), then 'source' (legacy)
            source_folder = project_folder / "backup"
            if not source_folder.exists():
                source_folder = project_folder / "source"

            if not source_folder.exists():
                logger.warning(f"소스 폴더를 찾을 수 없음: {source_folder}")
                return 0

            # Python 파일 검색
            python_files = list(source_folder.rglob("*.py"))

            for py_file in python_files:
                try:
                    md_file = self._get_md_path(py_file, source_folder, md_output_folder)
                    md_file.parent.mkdir(parents=True, exist_ok=True)

                    # MD 내용 생성
                    content = await self._generate_md_from_python(py_file)
                    
                    with open(md_file, 'w', encoding='utf-8') as f:
                        f.write(content)

                    logger.info(f"MD 생성 완료: {md_file}")
                    md_count += 1

                except Exception as e:
                    logger.error(f"MD 생성 실패 ({py_file}): {str(e)}")
                    continue

            logger.info(f"프로젝트 MD 생성 완료: {md_count}개 파일")
            return md_count

        except Exception as e:
            logger.error(f"프로젝트 MD 생성 중 오류: {str(e)}")
            raise

    def _get_md_path(self, py_file: Path, source_folder: Path, md_output_folder: Path) -> Path:
        """Python 파일에 대응하는 MD 경로 생성"""
        rel_path = py_file.relative_to(source_folder)
        md_name = rel_path.with_suffix('.md')
        return md_output_folder / md_name

    async def _generate_md_from_python(self, py_file: Path) -> str:
        """Python 파일을 분석하여 MD 생성"""
        try:
            with open(py_file, 'r', encoding='utf-8') as f:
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
                    class_info = {
                        "name": node.name,
                        "docstring": ast.get_docstring(node) or "N/A",
                        "methods": []
                    }
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            class_info["methods"].append({
                                "name": item.name,
                                "docstring": ast.get_docstring(item) or "N/A"
                            })
                    classes.append(class_info)
                elif isinstance(node, ast.FunctionDef) and node.col_offset == 0:
                    functions.append({
                        "name": node.name,
                        "docstring": ast.get_docstring(node) or "N/A"
                    })

            # MD 콘텐츠 작성
            title = py_file.stem

            summary = file_docstring.split('\n')[0] if file_docstring else f"{title} 모듈"

            role = file_docstring if file_docstring else "주요 기능을 수행하는 모듈입니다"

            # 주요 흐름
            main_flow = "```\n"
            if classes:
                main_flow += "클래스:\n"
                for cls in classes:
                    main_flow += f"  - {cls['name']}: {cls['docstring']}\n"
            if functions:
                main_flow += "\n함수:\n"
                for func in functions:
                    main_flow += f"  - {func['name']}(): {func['docstring']}\n"
            main_flow += "```\n"

            # 구조
            structure = "- **파일명**: " + py_file.name + "\n"
            if classes:
                structure += "- **클래스**:\n"
                for cls in classes:
                    structure += f"  - `{cls['name']}`\n"
                    for method in cls["methods"]:
                        structure += f"    - `{method['name']}`()\n"
            if functions:
                structure += "- **함수**:\n"
                for func in functions:
                    structure += f"  - `{func['name']}`()\n"

            # 의존성
            dependencies = "```\n" + "\n".join(sorted(imports)) + "\n```\n" if imports else "없음"

            # 함수/메서드
            methods = ""
            if classes:
                for cls in classes:
                    methods += f"\n### {cls['name']}\n"
                    if cls["methods"]:
                        for method in cls["methods"]:
                            methods += f"- **{method['name']}()**: {method['docstring']}\n"
            if functions:
                methods += "\n### 모듈 함수\n"
                for func in functions:
                    methods += f"- **{func['name']}()**: {func['docstring']}\n"

            # 사용 예시
            usage = "해당 모듈의 클래스나 함수를 import하여 사용합니다.\n\n```python\nfrom {}.{} import ...\n```".format(
                py_file.parent.name, py_file.stem
            )

            # 주의사항
            warnings = "- 이 문서는 자동으로 생성되었습니다\n- 최신 정보는 소스코드를 참고하시기 바랍니다"

            # MD 생성
            md_content = self.template.format(
                title=f"📄 {title}",
                summary=summary,
                role=role,
                main_flow=main_flow,
                structure=structure,
                dependencies=dependencies,
                methods=methods if methods else "없음",
                usage=usage,
                warnings=warnings,
                created_date=datetime.now().isoformat(),
                updated_date=datetime.now().isoformat()
            )

            return md_content

        except Exception as e:
            logger.error(f"Python 파일 분석 실패 ({py_file}): {str(e)}")
            raise

    async def rebuild_md(self, project_folder: Path) -> dict:
        """프로젝트 MD 재생성"""
        try:
            md_folder = project_folder / "knowledge"
            md_count = await self.generate_md_for_project(project_folder, md_folder)

            result = {
                "status": "success",
                "generated_md_count": md_count,
                "message": f"{md_count}개의 MD 파일이 생성되었습니다",
                "timestamp": datetime.now().isoformat()
            }

            # 메타데이터 업데이트
            meta_file = project_folder / "md_build.json"
            with open(meta_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

            logger.info(f"MD 재생성 완료: {result}")
            return result

        except Exception as e:
            logger.error(f"MD 재생성 실패: {str(e)}")
            raise


# 전역 인스턴스
md_generator = MDGenerator()

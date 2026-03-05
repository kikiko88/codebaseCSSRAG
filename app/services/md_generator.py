"""다국어 지원 MD 문서 생성 및 관리 서비스"""
import json
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from loguru import logger

from app.services.parsers import parser_registry
from app.services.parsers.base_parser import ParseResult, ClassInfo, MethodInfo


class MultiLanguageMDGenerator:
    """다국어 코드를 분석하여 MD 문서 자동 생성"""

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
- 언어: {language}
"""

    async def generate_md_for_project(self, project_folder: Path, md_output_folder: Path) -> dict:
        """
        프로젝트의 모든 지원 언어 파일을 분석하여 MD 생성
        
        Returns:
            dict: 언어별 생성된 파일 수 통계
        """
        try:
            stats = {}
            
            # Check for 'backup' folder first (new structure), then 'source' (legacy)
            source_folder = project_folder / "backup"
            if not source_folder.exists():
                source_folder = project_folder / "source"

            if not source_folder.exists():
                logger.warning(f"소스 폴더를 찾을 수 없음: {source_folder}")
                return {"total": 0}

            # 지원하는 모든 확장자의 파일 검색
            supported_extensions = parser_registry.get_supported_extensions()
            logger.info(f"지원하는 파일 확장자: {supported_extensions}")
            
            all_files = []
            for ext in supported_extensions:
                pattern = f"*{ext}"
                files = list(source_folder.rglob(pattern))
                all_files.extend(files)
                logger.info(f"{ext} 파일 {len(files)}개 발견")

            for code_file in all_files:
                try:
                    # 파일 파싱
                    parse_result = parser_registry.parse(code_file)
                    if parse_result is None:
                        continue
                    
                    # MD 경로 생성
                    md_file = self._get_md_path(code_file, source_folder, md_output_folder)
                    md_file.parent.mkdir(parents=True, exist_ok=True)

                    # MD 내용 생성
                    content = self._generate_md_from_parse_result(parse_result)
                    
                    with open(md_file, 'w', encoding='utf-8') as f:
                        f.write(content)

                    logger.info(f"MD 생성 완료: {md_file} ({parse_result.language})")
                    
                    # 통계 업데이트
                    lang = parse_result.language
                    stats[lang] = stats.get(lang, 0) + 1

                except Exception as e:
                    logger.error(f"MD 생성 실패 ({code_file}): {str(e)}")
                    continue

            total = sum(stats.values())
            stats["total"] = total
            
            logger.info(f"프로젝트 MD 생성 완료: {stats}")
            return stats

        except Exception as e:
            logger.error(f"프로젝트 MD 생성 중 오류: {str(e)}")
            raise

    def _get_md_path(self, code_file: Path, source_folder: Path, md_output_folder: Path) -> Path:
        """코드 파일에 대응하는 MD 경로 생성"""
        rel_path = code_file.relative_to(source_folder)
        md_name = rel_path.with_suffix('.md')
        return md_output_folder / md_name

    def _generate_md_from_parse_result(self, result: ParseResult) -> str:
        """파싱 결과를 MD로 변환"""
        try:
            title = result.file_path.stem
            language = result.language

            # 개요
            summary = result.file_docstring.split('\n')[0] if result.file_docstring else f"{title} 모듈"

            # 역할
            role = result.file_docstring if result.file_docstring else f"주요 기능을 수행하는 {language} 모듈입니다"

            # 주요 흐름
            main_flow = self._generate_main_flow(result)

            # 구조
            structure = self._generate_structure(result)

            # 의존성
            dependencies = self._generate_dependencies(result)

            # 함수/메서드
            methods = self._generate_methods_section(result)

            # 사용 예시
            usage = self._generate_usage_example(result)

            # 주의사항
            warnings = f"- 이 문서는 자동으로 생성되었습니다\n- 최신 정보는 소스코드를 참고하시기 바랍니다\n- 언어: {language}"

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
                updated_date=datetime.now().isoformat(),
                language=language
            )

            return md_content

        except Exception as e:
            logger.error(f"MD 생성 실패 ({result.file_path}): {str(e)}")
            raise

    def _generate_main_flow(self, result: ParseResult) -> str:
        """주요 흐름 섹션 생성"""
        flow = "```\n"
        
        if result.classes:
            flow += "클래스:\n"
            for cls in result.classes:
                flow += f"  - {cls.name}: {cls.docstring}\n"
        
        if result.functions:
            flow += "\n함수:\n"
            for func in result.functions:
                flow += f"  - {func.name}(): {func.docstring}\n"
        
        flow += "```\n"
        return flow

    def _generate_structure(self, result: ParseResult) -> str:
        """구조 섹션 생성"""
        structure = f"- **파일명**: {result.file_path.name}\n"
        structure += f"- **언어**: {result.language}\n"
        
        if result.classes:
            structure += "- **클래스**:\n"
            for cls in result.classes:
                structure += f"  - `{cls.name}`\n"
                
                # 필드
                if cls.fields:
                    structure += "    - 필드:\n"
                    for field in cls.fields:
                        field_str = f"      - `{field.name}`"
                        if field.type:
                            field_str += f": {field.type}"
                        structure += field_str + "\n"
                
                # 메서드
                if cls.methods:
                    structure += "    - 메서드:\n"
                    for method in cls.methods:
                        structure += f"      - `{method.name}`()\n"
        
        if result.functions:
            structure += "- **함수**:\n"
            for func in result.functions:
                structure += f"  - `{func.name}`()\n"
        
        return structure

    def _generate_dependencies(self, result: ParseResult) -> str:
        """의존성 섹션 생성"""
        if not result.imports:
            return "없음"
        
        deps = "```\n"
        deps += "\n".join(sorted(result.imports))
        deps += "\n```\n"
        return deps

    def _generate_methods_section(self, result: ParseResult) -> str:
        """함수/메서드 섹션 생성"""
        methods = ""
        
        if result.classes:
            for cls in result.classes:
                methods += f"\n### {cls.name}\n"
                methods += f"{cls.docstring}\n\n"
                
                if cls.methods:
                    for method in cls.methods:
                        params_str = ", ".join(method.parameters) if method.parameters else ""
                        return_str = f" -> {method.return_type}" if method.return_type else ""
                        
                        methods += f"- **{method.name}({params_str}){return_str}**: {method.docstring}\n"
        
        if result.functions:
            methods += "\n### 모듈 함수\n"
            for func in result.functions:
                params_str = ", ".join(func.parameters) if func.parameters else ""
                return_str = f" -> {func.return_type}" if func.return_type else ""
                
                methods += f"- **{func.name}({params_str}){return_str}**: {func.docstring}\n"
        
        return methods

    def _generate_usage_example(self, result: ParseResult) -> str:
        """사용 예시 생성"""
        lang = result.language.lower()
        
        if lang == "python":
            return f"해당 모듈의 클래스나 함수를 import하여 사용합니다.\n\n```python\nfrom {result.file_path.parent.name}.{result.file_path.stem} import ...\n```"
        elif lang == "java":
            package = result.file_docstring.replace("Package: ", "") if "Package:" in result.file_docstring else "com.example"
            return f"해당 클래스를 import하여 사용합니다.\n\n```java\nimport {package}.{result.file_path.stem};\n```"
        elif lang == "javascript":
            return f"해당 모듈을 import하여 사용합니다.\n\n```javascript\nimport {{ ... }} from './{result.file_path.stem}';\n```"
        else:
            return "소스코드를 참고하여 사용하시기 바랍니다."

    async def rebuild_md(self, project_folder: Path) -> dict:
        """프로젝트 MD 재생성"""
        try:
            md_folder = project_folder / "knowledge"
            stats = await self.generate_md_for_project(project_folder, md_folder)

            result = {
                "status": "success",
                "generated_md_count": stats.get("total", 0),
                "language_stats": {k: v for k, v in stats.items() if k != "total"},
                "message": f"{stats.get('total', 0)}개의 MD 파일이 생성되었습니다",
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
md_generator = MultiLanguageMDGenerator()

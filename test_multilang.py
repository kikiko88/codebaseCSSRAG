"""다국어 파서 테스트 스크립트"""
import asyncio
from pathlib import Path
import sys

# 프로젝트 루트를 Python 경로에 추가
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.parsers import parser_registry
from app.services.md_generator import md_generator
from loguru import logger


async def test_parsers():
    """파서 테스트"""
    print("\n" + "="*60)
    print("  다국어 파서 테스트")
    print("="*60 + "\n")
    
    # 지원 언어 출력
    print("📋 지원 언어:")
    for lang in parser_registry.get_supported_languages():
        print(f"  - {lang}")
    
    print("\n📂 지원 파일 확장자:")
    for ext in parser_registry.get_supported_extensions():
        print(f"  - {ext}")
    
    print("\n" + "="*60)
    print("  테스트 완료!")
    print("="*60 + "\n")
    
    # 사용 예시
    print("💡 사용 예시:")
    print("""
    # Python 파일 파싱
    result = parser_registry.parse(Path("example.py"))
    
    # Java 파일 파싱
    result = parser_registry.parse(Path("Example.java"))
    
    # JavaScript 파일 파싱
    result = parser_registry.parse(Path("example.js"))
    
    # MD 생성
    await md_generator.rebuild_md(project_folder)
    """)


if __name__ == "__main__":
    asyncio.run(test_parsers())

"""CBLA 서버 실행 스크립트"""
import sys
import os

# 프로젝트 루트를 Python 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    import uvicorn
    from app.core.config import config

    print("")
    print("=" * 60)
    print("  CBLA - CodeBase Log Analyzer")
    print("  Source Code Based Log Analysis CS System")
    print("=" * 60)
    print("")
    print(f"  Server: http://{config.server_host}:{config.server_port}")
    print(f"  API Docs: http://{config.server_host}:{config.server_port}/docs")
    print(f"  Code Mode: {'Git' if config.type_code == 0 else 'Local'}")
    print(f"  Source: {config.local_source_path if config.type_code == 1 else config.git_config.get('repository', '')}")
    print("")

    uvicorn.run(
        "app.main:app",
        host=config.server_host,
        port=config.server_port,
        reload=config.debug
    )

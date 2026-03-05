"""FastAPI 메인 애플리케이션"""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from contextlib import asynccontextmanager
from loguru import logger

from app.core.config import config
from app.core.logging import setup_logging
from app.api import analyze, admin, projects


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 수명주기 관리"""
    # 시작 시
    setup_logging()
    logger.info("CBLA Server starting...")
    logger.info(f"Server: {config.server_host}:{config.server_port}")
    logger.info(f"Code source mode: {'Git' if config.type_code == 0 else 'Local'}")

    # Ollama 연결 확인
    from app.services.llm_service import llm_service
    if await llm_service.check_health():
        logger.info("Ollama connection: OK")
    else:
        logger.warning("Ollama connection: FAILED - Make sure Ollama is running")

    yield

    # 종료 시
    logger.info("CBLA Server shutting down...")


# FastAPI 앱 생성
app = FastAPI(
    title="CBLA - CodeBase Log Analyzer",
    description="소스코드 기반 로그 분석 CS 시스템",
    version="1.0.0",
    lifespan=lifespan
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 라우터 등록
app.include_router(analyze.router)
app.include_router(admin.router)
app.include_router(projects.router)

# 정적 파일 (웹 프론트엔드)
web_path = Path(__file__).parent.parent / "web"
if web_path.exists():
    app.mount("/static", StaticFiles(directory=str(web_path)), name="static")


@app.get("/")
async def root():
    """메인 페이지"""
    index_path = web_path / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "CBLA API Server", "docs": "/docs"}


@app.get("/projects.html")
async def projects_page():
    """프로젝트 관리 페이지"""
    page_path = web_path / "projects.html"
    if page_path.exists():
        return FileResponse(str(page_path))
    return {"detail": "Page not found"}


@app.get("/health")
async def health_check():
    """헬스 체크"""
    return {"status": "healthy"}


def run():
    """서버 실행"""
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=config.server_host,
        port=config.server_port,
        reload=config.debug
    )


if __name__ == "__main__":
    run()

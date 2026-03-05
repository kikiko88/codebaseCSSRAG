@echo off
chcp 65001 > nul
title CBLA Setup

echo.
echo ═══════════════════════════════════════════════════════════
echo   CBLA - Setup
echo ═══════════════════════════════════════════════════════════
echo.

REM Python 버전 확인
python --version
if errorlevel 1 (
    echo [ERROR] Python이 설치되어 있지 않습니다.
    echo Python 3.11.8을 설치해주세요.
    pause
    exit /b 1
)

REM 가상환경 생성
echo.
echo [1/3] 가상환경 생성 중...
if not exist "venv" (
    python -m venv venv
)

REM 가상환경 활성화
call venv\Scripts\activate.bat

REM 패키지 설치
echo.
echo [2/3] 패키지 설치 중...
pip install -r requirements.txt

REM PyTorch 설치 (CUDA 12.6) - 사용자 요청에 따라 자동 실행
echo.
echo [2.1/3] PyTorch 설치 준비...
echo PyTorch 관련 기존 패키지 제거 중...
pip uninstall torch torchvision torchaudio -y
echo PyTorch (torch, torchvision) 설치 중 (CUDA 12.6 인덱스 사용)...
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu126


REM Ollama 모델 확인
echo.
echo [3/3] Ollama 모델 확인...
echo.
echo Ollama가 실행 중이어야 합니다.
echo 다음 모델이 필요합니다:
echo   - gemma3:12b
echo   - snowflake-arctic-embed
echo.
echo 모델이 없다면 다음 명령어로 설치하세요:
echo   ollama pull gemma3:12b
echo   ollama pull snowflake-arctic-embed
echo.

echo ═══════════════════════════════════════════════════════════
echo   설치 완료!
echo.
echo   실행 방법:
echo     1. Ollama 실행 확인
echo     2. run.bat 실행
echo     3. 브라우저에서 http://localhost:8080 접속
echo ═══════════════════════════════════════════════════════════
echo.

pause

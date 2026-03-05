@echo off
chcp 65001 > nul
title CBLA - CodeBase Log Analyzer

echo.
echo ═══════════════════════════════════════════════════════════
echo   CBLA - CodeBase Log Analyzer
echo   소스코드 기반 로그 분석 CS 시스템
echo ═══════════════════════════════════════════════════════════
echo.

REM 가상환경 활성화 (있는 경우)
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

REM 서버 실행
python run.py

pause

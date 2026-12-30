@echo off
cd /d "%~dp0"
where gh >nul 2>nul || (echo Install GitHub CLI: winget install GitHub.cli & pause & exit /b 1)
gh auth status --hostname github.com >nul 2>&1 || gh auth login --hostname github.com --web
where py >nul 2>nul
if errorlevel 1 (python relay.py) else (py -3 relay.py)
pause

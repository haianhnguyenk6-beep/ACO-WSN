@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
 py -3 -m v113_study verify
) else (
 python -m v113_study verify
)
pause

@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACO-WSN Research Demo
echo ================================================
echo  ACO-WSN - MO DEMO
 echo ================================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" launch.py
) else (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 launch.py
    ) else (
        python launch.py
    )
)
if errorlevel 1 (
    echo Loi khi mo demo. Kiem tra Python hoac giai nen lai ZIP.
)
pause

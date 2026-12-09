@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACO-WSN - WINDOWS CHECK
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Run START_FOR_ALL.bat, then close the demo.
    pause
    exit /b 2
)
".venv\Scripts\python.exe" -c "import sys,numpy; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0); print(sys.version); print('NumPy',numpy.__version__)"
if errorlevel 1 (
    echo Compatible NumPy required. Run START_FOR_ALL.bat and choose Y to install NumPy.
    pause
    exit /b 3
)
".venv\Scripts\python.exe" "CORE\bootstrap.py" --check > "KIEM_TRA_WINDOWS_LOG.txt" 2>&1
set "RESULT=%ERRORLEVEL%"
type "KIEM_TRA_WINDOWS_LOG.txt"
if not "%RESULT%"=="0" (
    echo [FAIL] See KIEM_TRA_WINDOWS_LOG.txt
    pause
    exit /b %RESULT%
)
".venv\Scripts\python.exe" "CORE\ENGINE\smoke_hc.py" >> "KIEM_TRA_WINDOWS_LOG.txt" 2>&1
set "RESULT=%ERRORLEVEL%"
type "KIEM_TRA_WINDOWS_LOG.txt"
if "%RESULT%"=="0" (echo [PASS] Auto checks, 12-mode smoke tests and document checks.) else (echo [FAIL] See log.)
echo Manual checks: START_FOR_ALL.bat, 7x7 and Intel 12 configurations, F5 PowerPoint.
pause
exit /b %RESULT%

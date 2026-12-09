@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACO-WSN - COURSE PROJECT - ONE START OFFLINE
set "BASE="
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys,numpy; assert (3,11)<=sys.version_info[:2]<=(3,14) and (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=.venv\Scripts\python.exe"
)
if not defined BASE (
    py -3.14 -c "import numpy,sys; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.14"
)
if not defined BASE (
    py -3.13 -c "import numpy,sys; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.13"
)
if not defined BASE (
    py -3.12 -c "import numpy,sys; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.12"
)
if not defined BASE (
    py -3.11 -c "import numpy,sys; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.11"
)
if not defined BASE (
    python -c "import numpy,sys; assert (3,11)<=sys.version_info[:2]<=(3,14) and (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
    if not errorlevel 1 set "BASE=python"
)
if not defined BASE if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)" >nul 2>nul
    if not errorlevel 1 set "BASE=.venv\Scripts\python.exe"
)
if not defined BASE (
    py -3.14 -c "import sys; assert sys.version_info[:2]==(3,14)" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.14"
)
if not defined BASE (
    py -3.13 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.13"
)
if not defined BASE (
    py -3.12 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.12"
)
if not defined BASE (
    py -3.11 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "BASE=py -3.11"
)
if not defined BASE (
    python -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)" >nul 2>nul
    if not errorlevel 1 set "BASE=python"
)
if not defined BASE (
    echo [ERROR] Python 3.11-3.14 not found. Install Python first.
    pause
    exit /b 2
)
echo ==========================================================
echo ACO-WSN - COURSE PROJECT - ONE START FOR ALL
echo Create a local virtual environment; no downloads without consent
echo ==========================================================
%BASE% "CORE\prepare_env.py"
if errorlevel 1 (
    echo [ERROR] Could not create the Python virtual environment.
    pause
    exit /b 3
)
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Cannot find .venv\Scripts\python.exe
    pause
    exit /b 4
)
set "ACO_AUTO_INSTALL_NUMPY=0"
".venv\Scripts\python.exe" -c "import numpy; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
if errorlevel 1 (
    echo [NOTE] NumPy is required for synthetic simulation.
    echo The dashboard and Intel Lab still work offline.
    choice /C YN /N /M "Install NumPy over the Internet now? [Y/N] "
    if not errorlevel 2 call :install_numpy
)
".venv\Scripts\python.exe" "CORE\bootstrap.py"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo.
    echo Startup error. Check Python and the extracted folder.
)
pause
exit /b %RESULT%

:install_numpy
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: --retries 1 --timeout 15 "numpy>=1.26,<3"
if errorlevel 1 echo [NOTE] NumPy installation failed. The dashboard still opens; rerun START_FOR_ALL when online.
exit /b 0

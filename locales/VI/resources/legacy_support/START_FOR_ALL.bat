@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACO-WSN - BAI TAP LON - ONE START OFFLINE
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
    echo [ERROR] Khong tim thay Python 3.11-3.14. Can cai Python truoc khi chay.
    pause
    exit /b 2
)
echo ==========================================================
echo ACO-WSN - BAI TAP LON - ONE START FOR ALL
echo Tao .venv tren may; khong tai Internet neu chua duoc dong y
echo ==========================================================
%BASE% "CORE\prepare_env.py"
if errorlevel 1 (
    echo [ERROR] Khong the tao moi truong Python ao.
    pause
    exit /b 3
)
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Khong tim thay .venv\Scripts\python.exe
    pause
    exit /b 4
)
set "ACO_AUTO_INSTALL_NUMPY=0"
".venv\Scripts\python.exe" -c "import numpy; assert (1,26)<=tuple(map(int,numpy.__version__.split('.')[:2]))<(3,0)" >nul 2>nul
if errorlevel 1 (
    echo [NOTE] Can NumPy de chay mo phong synthetic.
    echo Dashboard va Intel Lab van chay offline.
    choice /C YN /N /M "Cai NumPy qua Internet ngay bay gio? [Y/N] "
    if not errorlevel 2 call :install_numpy
)
".venv\Scripts\python.exe" "CORE\bootstrap.py"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo.
    echo Loi khi khoi chay. Kiem tra Python va thu muc da giai nen.
)
pause
exit /b %RESULT%

:install_numpy
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: --retries 1 --timeout 15 "numpy>=1.26,<3"
if errorlevel 1 echo [NOTE] Chua cai duoc NumPy. Dashboard van mo; chay START_FOR_ALL lai khi co mang.
exit /b 0

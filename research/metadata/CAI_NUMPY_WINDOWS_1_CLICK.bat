@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACO-WSN - Cai NumPy tu dong

echo ================================================
echo  ACO-WSN - CAI NUMPY TU DONG
 echo ================================================
echo.

if exist ".venv\Scripts\python.exe" goto :install

echo [1/3] Kiem tra Python 3.11 - 3.13...
set "BOOTSTRAP="
for %%V in (3.13 3.12 3.11) do (
    if not defined BOOTSTRAP (
        py -%%V -c "import sys; exit(0)" >nul 2>&1
        if not errorlevel 1 set "BOOTSTRAP=py -%%V"
    )
)
if not defined BOOTSTRAP (
    python -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,13)" >nul 2>&1
    if not errorlevel 1 set "BOOTSTRAP=python"
)
if not defined BOOTSTRAP (
    echo [LOI] Khong thay Python 3.11, 3.12 hoac 3.13.
    echo Cai Python tu https://www.python.org/downloads/
    goto :failed
)
echo Dang tao moi truong Python rieng trong thu muc .venv ...
%BOOTSTRAP% -m venv ".venv"
if errorlevel 1 goto :failed

:install
if not exist ".venv\Scripts\python.exe" goto :failed
echo.
echo [2/3] Cai NumPy - can Internet lan dau...
".venv\Scripts\python.exe" -m pip install "numpy>=1.26,<3"
if errorlevel 1 goto :failed

echo.
echo [3/3] Xac minh NumPy...
".venv\Scripts\python.exe" -c "import sys,numpy; print('OK - NumPy:',numpy.__version__); print('Python:',sys.version.split()[0]); print('Interpreter:',sys.executable)"
if errorlevel 1 goto :failed

echo.
echo ================================================
echo  THANH CONG: DA CAI VA KIEM TRA NUMPY!
echo  Mo MO_DEMO_WINDOWS.bat de chay du an.
echo  Neu dung PyCharm: chon .venv\Scripts\python.exe
 echo ================================================
pause
exit /b 0

:failed
echo.
echo [LOI] Cai NumPy chua thanh cong.
echo Kiem tra Internet, Python 3.11-3.13 va thong bao loi ben tren.
echo Neu can, chup anh cua so nay gui vao ChatGPT.
pause
exit /b 1

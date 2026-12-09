@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
echo =============================================
echo TAI TAO BAO CAO NCKH TREN INTEL LAB - KHONG CAN NUMPY
%ECHO_OFF%
%PY% paper_research.py --mode full
if errorlevel 1 (
  echo LOI: Kiem tra phien ban Python 3.11-3.13 va file du lieu.
  pause
  exit /b 1
)
start "" "NCKH_REPORT\INDEX.html"
echo HOAN THANH. File bao cao: NCKH_REPORT\INDEX.html
pause

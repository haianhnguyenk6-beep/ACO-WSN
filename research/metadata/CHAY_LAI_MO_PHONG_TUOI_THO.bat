@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
echo === ACO-WSN: TAI LAP MO PHONG TUOI THO MANG ===
%PY% lifetime_study.py --mode full --out LIFETIME_REPORT
if errorlevel 1 (
  echo LOI KHI CHAY. Xem huong dan trong README_NCKH.md
  pause
  exit /b 1
)
start "" "LIFETIME_REPORT\INDEX.html"
echo DA HOAN THANH - KHONG PHAI KET QUA DO THUC DIA.
pause

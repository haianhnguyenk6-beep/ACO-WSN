@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
echo === KIEM TRA TOAN BO NCKH ===
%PY% -m unittest discover -s tests -v
if errorlevel 1 goto error
%PY% paper_research.py --mode full --out NCKH_REPORT
if errorlevel 1 goto error
%PY% lifetime_study.py --mode full --out LIFETIME_REPORT
if errorlevel 1 goto error
%PY% verify_nckh_complete.py
if errorlevel 1 goto error
start "" "NCKH_REPORT\INDEX.html"
start "" "LIFETIME_REPORT\INDEX.html"
echo HOAN THANH 2 NHOM THUC NGHIEM MO PHONG. KHONG PHAI THU NGHIEM HIEN TRUONG.
pause
exit /b 0
:error
echo LOI: KIEM TRA PYTHON 3.11-3.13 VA FILE INPUT.
pause
exit /b 1

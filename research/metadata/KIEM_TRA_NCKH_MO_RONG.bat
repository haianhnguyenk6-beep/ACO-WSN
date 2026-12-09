@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% -m unittest discover -s tests -v
if errorlevel 1 goto fail
%PY% verify_nckh_complete.py
if errorlevel 1 goto fail
echo THANH CONG: DA XAC MINH BO NCKH
pause
exit /b 0
:fail
echo LOI: KIEM TRA THONG BAO O TREN
pause
exit /b 1

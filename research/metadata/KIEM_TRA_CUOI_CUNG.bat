@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% -m unittest discover -s tests -v
if errorlevel 1 goto error
%PY% verify_nckh_package.py
if errorlevel 1 goto error
%PY% final_audit.py
if errorlevel 1 goto error
%PY% verify_delivery.py
if errorlevel 1 goto error
echo XAC MINH THANH CONG
pause
exit /b 0
:error
echo CO LOI KIEM TRA. XEM DONG THONG BAO TRONG TERMINAL.
pause
exit /b 1

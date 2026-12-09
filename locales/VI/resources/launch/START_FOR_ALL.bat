@echo off
setlocal EnableExtensions
cd /d "%~dp0Bai_Lam"
if errorlevel 1 goto missing
title ACO WSN VI - START FOR ALL
set "PY="
if exist ".venv_addin\Scripts\python.exe" (
 ".venv_addin\Scripts\python.exe" -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)" >nul 2>nul
 if not errorlevel 1 set "PY=.venv_addin\Scripts\python.exe"
)
for %%v in (3.13 3.14 3.12 3.11) do if not defined PY (
 py -%%v -c "import sys" >nul 2>nul
 if not errorlevel 1 set "PY=py -%%v"
)
if not defined PY (
 python -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)" >nul 2>nul
 if not errorlevel 1 set "PY=python"
)
if not defined PY goto offline
%PY% "Office_Addin\start.py" --lang VI %*
if errorlevel 1 goto offline
exit /b 0
:offline
echo Python/live demo unavailable. Opening saved presentation and results.
start "" "%CD%\Presentation_VI.pptx"
start "" "%CD%\Demo\Interactive_VI.html"
pause
exit /b 0
:missing
echo Extract the entire ZIP first.
pause
exit /b 1

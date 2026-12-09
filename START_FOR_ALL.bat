@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "LANG=VI"
if /I "%~1"=="EN" set "LANG=EN"
set "PY="
for %%v in (3.13 3.14 3.12 3.11) do if not defined PY (
 py -%%v -c "import sys" >nul 2>nul
 if not errorlevel 1 set "PY=py -%%v"
)
if not defined PY (
 python -c "import sys; assert (3,11)<=sys.version_info[:2]<=(3,14)" >nul 2>nul
 if not errorlevel 1 set "PY=python"
)
if not defined PY (
 goto offline
)
%PY% tools\build.py --lang %LANG% --ensure
if errorlevel 1 goto offline
if /I "%~1"=="EN" shift
if /I "%~1"=="VI" shift
call ".build\%LANG%\ACO_WSN_%LANG%\START_FOR_ALL.bat" %1 %2 %3
exit /b %errorlevel%
:offline
echo Live demo unavailable. Opening source presentation and saved PDF.
start "" "%~dp0locales\%LANG%\presentations\Presentation.pptx"
if errorlevel 1 start "" "%~dp0locales\%LANG%\presentations\Presentation.pdf"
pause
exit /b 1

@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "LANG="
if exist "..\Presentation_VI.pptx" set "LANG=VI"
if exist "..\Presentation_EN.pptx" (
 if defined LANG goto invalid
 set "LANG=EN"
)
if not defined LANG goto invalid
set "PY="
if exist "..\.venv_addin\Scripts\python.exe" (
 "..\.venv_addin\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
 if not errorlevel 1 set "PY=..\.venv_addin\Scripts\python.exe"
)
for %%v in (3.13 3.14 3.12 3.11) do if not defined PY (
 py -%%v -c "import sys" >nul 2>nul
 if not errorlevel 1 set "PY=py -%%v"
)
if not defined PY (
 python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
 if not errorlevel 1 set "PY=python"
)
if not defined PY (
 echo Python 3.11 or later is required.
 pause
 exit /b 1
)
%PY% "%~dp0verify_office.py" --lang %LANG%
set "RESULT=%ERRORLEVEL%"
echo.
if "%RESULT%"=="0" (
 echo Structure PASS. You still must test Slide Show inside PowerPoint.
) else (
 echo Structure not verified. Insert the correct Content Add-in and save the separate Embedded copy.
)
pause
exit /b %RESULT%
:invalid
echo Cannot identify the package language. Extract the entire ZIP.
pause
exit /b 1

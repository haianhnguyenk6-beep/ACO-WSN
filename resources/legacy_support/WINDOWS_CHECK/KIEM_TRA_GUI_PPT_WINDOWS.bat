@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
echo Close the selected demo and PowerPoint presentation first.
echo Paste the path of the EXTRACTED demo folder containing CORE and START_FOR_ALL.bat.
set "ROOT="
set /p "ROOT=Project folder: "
set "ROOT=%ROOT:"=%"
if not exist "%ROOT%\CORE\bootstrap.py" goto bad
if not exist "%ROOT%\.venv\Scripts\python.exe" goto badenv
set "PY=%ROOT%\.venv\Scripts\python.exe"
set "LOG=%~dp0WINDOWS_E2E_LOG.txt"
set "UI=SKIPPED"
set "PPT=SKIPPED"
set "RESULT=0"
>"%LOG%" echo Project: "%ROOT%"
"%PY%" -c "import site; site.addsitedir(r'%~dp0.qa_tools'); import playwright.sync_api" >nul 2>nul
if not errorlevel 1 goto ui
choice /C YN /N /M "Install optional Playwright test client in this checker folder? Internet required [Y/N] "
if errorlevel 2 goto skipui
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: --target "%~dp0.qa_tools" playwright
if errorlevel 1 goto skipui
:ui
echo Browser test: do not operate the test window while it runs.
"%PY%" "%~dp0kiem_tra_ui.py" "%ROOT%" >>"%LOG%" 2>&1
set "UI=%ERRORLEVEL%"
>>"%LOG%" echo Browser exit code: %UI%
goto ppt
:skipui
>>"%LOG%" echo Browser test SKIPPED: optional Playwright unavailable.
:ppt
choice /C YN /N /M "Run native Microsoft PowerPoint slideshow click-count test? [Y/N] "
if errorlevel 2 goto skipppt
powershell.exe -NoProfile -File "%~dp0kiem_tra_ppt.ps1" -Project "%ROOT%" >>"%LOG%" 2>&1
set "PPT=%ERRORLEVEL%"
>>"%LOG%" echo PowerPoint exit code: %PPT%
goto done
:skipppt
>>"%LOG%" echo PowerPoint test SKIPPED.
:done
if not "%UI%"=="0" if not "%UI%"=="SKIPPED" set "RESULT=1"
if not "%PPT%"=="0" if not "%PPT%"=="SKIPPED" set "RESULT=1"
if "%RESULT%"=="0" if "%UI%"=="SKIPPED" set "RESULT=4"
if "%RESULT%"=="0" if "%PPT%"=="SKIPPED" set "RESULT=4"
>>"%LOG%" echo Final result: %RESULT% ^(0=PASS, 1=FAIL, 4=INCOMPLETE^)
type "%LOG%"
echo Also open PPTX with F5 and verify visuals manually. Do not change browser/security policy.
echo Save this log before checking the other language.
pause
exit /b %RESULT%
:bad
echo Select the extracted demo folder, not the ZIP or its parent folder.
pause
exit /b 2
:badenv
echo Run START_FOR_ALL.bat first to create the virtual environment, then close the demo.
pause
exit /b 3

@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "REPO=https://github.com/haianhnguyenk6-beep/ACO-WSN.git"
where git >nul 2>&1
if errorlevel 1 (
  echo Git is not installed or is not on PATH.
  echo Install Git for Windows: https://git-scm.com/download/win
  goto fail
)
if exist "build_map.json" goto ready
if exist "ACO_WSN\build_map.json" (
  cd /d "ACO_WSN"
  goto ready
)
echo Extract ACO_WSN_GitHub^(1^).zip first.
echo Place this BAT beside the extracted ACO_WSN folder or inside it.
goto fail
:ready
if not exist "src\" goto fail
if not exist "tools\build.py" goto fail
if not exist ".gitignore" goto fail
echo Project: %CD%
echo Target: %REPO%
echo WARNING: Target repository is PUBLIC.
echo Review student information and dataset redistribution rights before publishing.
choice /C YN /N /M "Publish this project to GitHub? [Y/N] "
if errorlevel 2 goto cancel
if not exist ".git" (
  git init -b main
  if errorlevel 1 goto fail
)
set "ORIGIN="
for /f "delims=" %%R in ('git remote get-url origin 2^>nul') do set "ORIGIN=%%R"
if not defined ORIGIN (
  git remote add origin "%REPO%"
  if errorlevel 1 goto fail
) else (
  if /I not "%ORIGIN%"=="%REPO%" (
    echo Existing origin does not match target. No push performed.
    goto fail
  )
)
git add -- .
if errorlevel 1 goto fail
git status --short
git diff --cached --quiet
if errorlevel 1 (
  git commit -m "Initial ACO-WSN refactored project"
  if errorlevel 1 (
    echo If Git asks for identity, configure your user.name and user.email, then retry.
    goto fail
  )
)
git branch -M main
if errorlevel 1 goto fail
git push -u origin main
if errorlevel 1 goto fail
echo.
echo PUSH SUCCESSFUL. Check your repository in GitHub.
start "" "https://github.com/haianhnguyenk6-beep/ACO-WSN"
pause
exit /b 0
:cancel
echo Cancelled. No push performed.
pause
exit /b 0
:fail
echo.
echo Push not completed. Read the error above and send a screenshot.
pause
exit /b 1

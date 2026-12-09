@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
echo [Intel Lab] Tai bang xac suat ket noi goc tu MIT...
echo Can ket noi Internet. File se luu o data\intel_lab\connectivity.txt.
"%PYTHON%" -c "from intel_lab import download; x=download('connectivity');print('THANH CONG:',x['name'],x['size_bytes'],'bytes')"
if errorlevel 1 (
  echo Loi khi tai. Hay mo https://db.csail.mit.edu/labdata/connectivity.txt
  echo va luu vao data\intel_lab\connectivity.txt.
) else (
  echo Mo MO_DEMO_WINDOWS.bat de chay doi chung voi Intel Lab.
)
pause
endlocal

@echo off
setlocal
cd /d "%~dp0"
if not exist "Local_TLS\localhost.cer" (
 echo No local certificate file found. Nothing was removed.
 pause
 exit /b 1
)
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $cert=[System.Security.Cryptography.X509Certificates.X509Certificate2]::new((Join-Path (Get-Location) 'Local_TLS\localhost.cer')); $thumb=$cert.Thumbprint; $store='Cert:\CurrentUser\Root\'+$thumb; Write-Host ('Certificate thumbprint: '+$thumb); if (-not (Test-Path -LiteralPath $store)) { Write-Host 'This exact certificate is not in the current user Root store.'; exit 0 }; $installed=Get-Item -LiteralPath $store; if ([Convert]::ToBase64String($installed.RawData) -ne [Convert]::ToBase64String($cert.RawData)) { throw 'Certificate mismatch. Refusing removal.' }; if ((Read-Host 'Remove only this certificate from CurrentUser Root? [y/N]') -ne 'y') { Write-Host 'Cancelled'; exit 1 }; Remove-Item -LiteralPath $store -ErrorAction Stop; Write-Host 'Removed from current user Root. Local_TLS files retained.'"
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%

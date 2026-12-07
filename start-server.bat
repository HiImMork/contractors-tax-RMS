@echo off
setlocal
cd /d "%~dp0"

rem Don't start a second copy if the server is already running on port 5500
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5500 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 exit /b 0

rem Start pythonw with no window at all. PowerShell's -WindowStyle Hidden is what keeps it invisible.
powershell -NoProfile -WindowStyle Hidden -Command ^
  "Start-Process -FilePath '%~dp0venv\Scripts\pythonw.exe' -ArgumentList 'serve.py' -WorkingDirectory '%~dp0' -WindowStyle Hidden"
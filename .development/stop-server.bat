@echo off
rem Stops only the process listening on port 1313 (the Tax Records server)
powershell -NoProfile -Command ^
  "$c = Get-NetTCPConnection -LocalPort 1313 -State Listen -ErrorAction SilentlyContinue;" ^
  "if ($c) { Stop-Process -Id $c.OwningProcess -Force; 'Server stopped.' } else { 'Server is not running.' }"
pause
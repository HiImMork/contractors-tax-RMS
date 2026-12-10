@echo off
rem
powershell -NoProfile -Command ^
  "$c = Get-NetTCPConnection -LocalPort 13130 -State Listen -ErrorAction SilentlyContinue;" ^
  "if ($c) { Stop-Process -Id $c.OwningProcess -Force; 'Server stopped.' } else { 'Server is not running.' }"
pause
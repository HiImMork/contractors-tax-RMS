@echo off
rem Stops only the server on port 5500, not every Python program on the PC
powershell -NoProfile -Command ^
  "$c = Get-NetTCPConnection -LocalPort 5500 -State Listen -ErrorAction SilentlyContinue;" ^
  "if ($c) { Stop-Process -Id $c.OwningProcess -Force; 'Server stopped.' } else { 'Server is not running.' }"
pause
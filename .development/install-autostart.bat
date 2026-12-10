@echo off
setlocal

set "PROJECT=%~dp0"
if "%PROJECT:~-1%"=="\" set "PROJECT=%PROJECT:~0,-1%"
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT=%STARTUP%\Tax Records Server.lnk"

if not exist "%PROJECT%\venv\Scripts\pythonw.exe" (
    echo Could not find %PROJECT%\venv\Scripts\pythonw.exe
    echo Create the virtual environment first: python -m venv venv
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%SHORTCUT%');" ^
  "$s.TargetPath = '%PROJECT%\start_server.bat';" ^
  "$s.WorkingDirectory = '%PROJECT%';" ^
  "$s.WindowStyle = 7;" ^
  "$s.Description = 'Starts the Tax Records server in the background';" ^
  "$s.Save()"

if errorlevel 1 (
    echo Could not create the startup shortcut.
    pause
    exit /b 1
)

echo Startup shortcut created:
echo %SHORTCUT%
echo The server will start hidden the next time you log in.
echo To start it now, run start_server.bat.
pause
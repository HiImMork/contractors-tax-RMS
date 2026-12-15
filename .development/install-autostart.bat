@echo off
setlocal

set "PROJECT=%~dp0.."
for %%I in ("%PROJECT%") do set "PROJECT=%%~fI"
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "LAUNCHER=%STARTUP%\Tax Records Server.vbs"

if not exist "%PROJECT%\venv\Scripts\pythonw.exe" (
    echo Could not find the virtual environment at:
    echo   %PROJECT%\venv\Scripts\pythonw.exe
    pause
    exit /b 1
)

rem The Startup folder runs .vbs files without a window, so the server starts hidden at login.
> "%LAUNCHER%" (
    echo Set shell = CreateObject("WScript.Shell"^)
    echo shell.CurrentDirectory = "%PROJECT%"
    echo shell.Run """%PROJECT%\venv\Scripts\pythonw.exe"" serve.py", 0, False
)

if errorlevel 1 (
    echo Could not create the startup file.
    pause
    exit /b 1
)

echo Autostart installed.
echo The server will start hidden at each login on port 1313.
echo To remove it, delete "Tax Records Server.vbs" from:
echo   %STARTUP%
pause
@echo off
setlocal
if "%~1"=="" goto start
if "%~1"=="--provisioning" goto provisioning
"%~dp0python\python.exe" "%~dp0src\windows_main.py" %*
exit /b %errorlevel%

:provisioning
del /q "%APPDATA%\kasual-desktop\.provisioned" 2>nul

:start
start "" "%~dp0python\pythonw.exe" "%~dp0src\windows_main.py"

@echo off
cd /d "%~dp0"
call "%~dp0find_python.bat"
if errorlevel 1 (
    pause
    exit /b 1
)
rem Sonic starts hidden: press Ctrl+Shift+M or use the tray icon to show it.
rem pyw / pythonw runs it without a console window.
start "" %PYW% src\sonic.py

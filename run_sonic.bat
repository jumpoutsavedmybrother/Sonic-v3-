@echo off
cd /d "%~dp0"
rem Sonic starts hidden: press Ctrl+Shift+M or use the tray icon to show it.
rem pythonw runs without a console window; fall back to python if it isn't on PATH.
where pythonw >nul 2>nul && (start "" pythonw src\sonic.py) || (start "" python src\sonic.py)

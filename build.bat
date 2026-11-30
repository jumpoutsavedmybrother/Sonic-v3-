@echo off
setlocal
cd /d "%~dp0"

rem  build.bat         builds dist\Sonic.exe (no console window)
rem  build.bat debug   same, but keeps a console window so you can see errors

call "%~dp0find_python.bat"
if errorlevel 1 goto :error

set WINMODE=--windowed
if /i "%~1"=="debug" set WINMODE=--console

echo.
echo === Using: %PY% ===
echo === Installing requirements ===
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error

echo.
echo === Building Sonic.exe ===
%PY% -m PyInstaller --noconfirm --clean --onefile %WINMODE% --name Sonic ^
  --paths src --icon src\app_icon.ico --add-data "src\app_icon.ico;." ^
  --collect-all customtkinter --collect-all winrt ^
  --hidden-import winrt.windows.foundation --hidden-import winrt.windows.foundation.collections ^
  --hidden-import winrt.windows.media.control --hidden-import winrt.windows.storage.streams ^
  --hidden-import pystray._win32 ^
  src\sonic.py
if errorlevel 1 goto :error

echo.
echo Done!  Your app is:  %~dp0dist\Sonic.exe
pause
exit /b 0

:error
echo.
echo Build failed - scroll up for the error message.
pause
exit /b 1

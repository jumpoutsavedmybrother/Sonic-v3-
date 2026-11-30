@echo off
cd /d "%~dp0"
call "%~dp0find_python.bat"
if errorlevel 1 goto :error

echo Using: %PY%
echo Installing Sonic's requirements...
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo Done. Start Sonic with run_sonic.bat
pause
exit /b 0

:error
echo.
echo Something went wrong - see the message above.
pause
exit /b 1

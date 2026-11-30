@echo off
cd /d "%~dp0"
echo Installing Sonic's requirements...
python -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo.
echo Done. Start Sonic with run_sonic.bat
pause
exit /b 0

:error
echo.
echo Something went wrong - see the message above.
echo (Is Python installed and added to PATH?)
pause
exit /b 1

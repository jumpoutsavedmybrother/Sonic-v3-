@echo off
rem Finds Python 3.12 (the version Sonic is built and tested with) and sets two variables for the file that called this:
rem   PY   runs Python with a console   (for installing and building)
rem   PYW  runs Python without a window (for starting Sonic)
set "PY="
set "PYW="

rem 1. the Windows "py" launcher, if Python 3.12 is installed
py -0 2>nul | findstr /c:"3.12" >nul && (set "PY=py -3.12" & set "PYW=pyw -3.12")

rem 2. otherwise plain "python", but only if that is 3.12
if not defined PY (
    python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>nul && (set "PY=python" & set "PYW=pythonw")
)

if not defined PY (
    echo.
    echo Sonic needs Python 3.12. Other versions, including 3.13, 3.14 and 3.15, are not supported.
    echo.
    echo Install Python 3.12 from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" in the installer, then run this again.
    echo ^(It is fine to keep a newer Python installed as well.^)
    exit /b 1
)
exit /b 0

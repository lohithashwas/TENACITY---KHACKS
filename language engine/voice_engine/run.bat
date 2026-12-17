@echo off
cd /d "%~dp0"
title Voice Engine
if exist ".venv\ok.txt" goto start

set "PY=py -3.11"
%PY% -V >nul 2>&1 && goto venv
set "PY=py -3.12"
%PY% -V >nul 2>&1 && goto venv
echo Installing Python 3.11...
winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
set PY="%LocalAppData%\Programs\Python\Python311\python.exe"
%PY% -V >nul 2>&1 || goto nopython

:venv
echo Creating environment...
%PY% -m venv .venv || goto fail
echo Installing packages (first time only, this takes a while)...
.venv\Scripts\python -m pip install --upgrade pip || goto fail
.venv\Scripts\python -m pip install -r requirements.txt || goto fail
echo ok> .venv\ok.txt

:start
.venv\Scripts\python app.py || goto fail
pause
exit /b 0

:nopython
echo Python could not be installed automatically. Install Python 3.11 from python.org, then run this again.
pause
exit /b 1

:fail
echo.
echo Something failed. Copy the messages above and send them.
pause
exit /b 1

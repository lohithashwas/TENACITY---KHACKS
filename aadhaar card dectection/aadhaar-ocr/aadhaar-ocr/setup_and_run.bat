@echo off
setlocal EnableDelayedExpansion
title Aadhaar OCR - Setup and Run
cd /d "%~dp0"
echo ============================================================
echo   Aadhaar number extraction - automatic setup and launch
echo ============================================================

set "PYEXE="
call :find_python
if not defined PYEXE (
    echo [1/4] Python 3.11 not found. Installing with winget...
    where winget >nul 2>&1
    if errorlevel 1 (
        echo winget is not available on this PC.
        echo Install Python 3.11 from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this file again.
        goto :fail
    )
    winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
    call :find_python
    if not defined PYEXE (
        echo Python was installed but is not visible yet. Close this window and run this file again.
        goto :fail
    )
) else (
    echo [1/4] Python found.
)

if not exist ".venv\Scripts\python.exe" (
    echo [2/4] Creating virtual environment...
    %PYEXE% -m venv .venv
    if errorlevel 1 goto :fail
) else (
    echo [2/4] Virtual environment exists.
)
set "VPY=.venv\Scripts\python.exe"

if not exist ".venv\.deps_ok" (
    echo [3/4] Installing dependencies ^(first run only, needs internet, a few minutes^)...
    "%VPY%" -m pip install --upgrade pip
    if errorlevel 1 goto :fail
    "%VPY%" -m pip install -r requirements.txt
    if errorlevel 1 goto :fail
    echo ok> ".venv\.deps_ok"
    echo Running self-tests...
    "%VPY%" -m pytest -q tests
) else (
    echo [3/4] Dependencies already installed.
)

echo [4/4] Starting app at http://localhost:8501 ^(browser will open; allow camera access^)
start "" cmd /c "timeout /t 5 >nul & start http://localhost:8501"
"%VPY%" -m streamlit run app.py
goto :eof

:find_python
for %%V in (3.11 3.12 3.10) do (
    if not defined PYEXE (
        py -%%V -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PYEXE=py -%%V"
    )
)
if not defined PYEXE if exist "%LocalAppData%\Programs\Python\Python311\python.exe" set PYEXE="%LocalAppData%\Programs\Python\Python311\python.exe"
exit /b 0

:fail
echo.
echo Setup failed. See the messages above.
pause
exit /b 1

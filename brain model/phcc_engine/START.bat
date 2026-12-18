@echo off
setlocal
title PHCC Clinical Engine
cd /d "%~dp0"
if not exist engine.py goto not_extracted
if not defined PHCC_MODEL set "PHCC_MODEL=qwen3.5:4b"

echo This will set up and run the PHCC prototype on this laptop.
echo If missing, it downloads Python, Ollama and the model %PHCC_MODEL% (several GB).
echo Continuing accepts the licence terms of those downloads.
echo Close this window to cancel, or
pause

echo.
echo [1/5] Python
call :find_python
if defined PY goto have_python
where winget >nul 2>&1 || goto no_winget
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
call :find_python
if not defined PY goto restart_needed
:have_python

echo.
echo [2/5] Self-test
%PY% -W ignore test_engine.py || goto failed
%PY% -W ignore test_supa.py || goto failed
if not exist history.db %PY% add_history.py

echo.
echo [3/5] Ollama
set "AI="
call :find_ollama
if defined OLLAMA goto have_ollama
where winget >nul 2>&1 || goto run_reports
winget install -e --id Ollama.Ollama --accept-source-agreements --accept-package-agreements
call :find_ollama
if not defined OLLAMA goto run_reports
:have_ollama
curl -s http://127.0.0.1:11434 >nul 2>&1 && goto server_ready
start "Ollama server" /min "%OLLAMA%" serve
timeout /t 8 /nobreak >nul
:server_ready

echo.
echo [4/5] Model %PHCC_MODEL%
"%OLLAMA%" show %PHCC_MODEL% >nul 2>&1 && goto have_model
"%OLLAMA%" pull %PHCC_MODEL% || goto run_reports
:have_model
set "AI=--llm"

:run_reports
echo.
echo [5/5] Creating reports
if not defined AI echo AI model not available. Reports will be made without the AI summary.
if exist .env goto env_ready
copy .env.example .env >nul
echo Notepad will open. Replace YOUR_EMAIL and YOUR_PASSWORD with the Supabase login, save, then close Notepad.
notepad .env
:env_ready
findstr /c:"VITALS_URL" .env >nul 2>&1 && goto vitals_ok
echo.>>.env
echo VITALS_URL=https://tiulswybnactdclgpfof.supabase.co>>.env
echo VITALS_KEY=sb_publishable_4FfMtc90ehuze_c6ogiv1w_GZCW1vtY>>.env
:vitals_ok
set "SRC="
findstr /c:"YOUR_" .env >nul 2>&1 && goto no_db
set "SRC=--supabase"
goto make_reports
:no_db
echo Supabase login not filled in. Using the made-up demo patient instead.
:make_reports
%PY% run.py case.json %SRC% %AI% || goto failed
start "" "output\latest\doctors_diagnosis_report.html"
start "" "output\latest\ai_insights_report.html"
start "" "output\latest\patient_interaction_summary_report.html"
echo.
echo Done. Reports are in the output\latest folder.
pause
exit /b 0

:find_python
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info<(3,9))" >nul 2>&1 && set "PY=py -3" && exit /b 0
python -c "import sys; sys.exit(sys.version_info<(3,9))" >nul 2>&1 && set "PY=python" && exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
exit /b 0

:find_ollama
set "OLLAMA="
for /f "delims=" %%i in ('where ollama 2^>nul') do set "OLLAMA=%%i"
if not defined OLLAMA if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
exit /b 0

:not_extracted
echo Please right-click the zip, choose "Extract All", then run START.bat from the new folder.
goto stop
:no_winget
echo winget was not found. Install "App Installer" from the Microsoft Store, then run this again.
goto stop
:restart_needed
echo Python was not found after installing. Restart the laptop and run START.bat again.
goto stop
:failed
echo Something failed. Read the message above.
echo If it mentions the Supabase login (400), open the file named .env in this folder with Notepad,
echo fix SUPABASE_USER_EMAIL and SUPABASE_USER_PASSWORD, save, and run START.bat again.
echo Otherwise take a screenshot of this window and share it.
:stop
pause
exit /b 1

@echo off
cd /d "%~dp0"
title Text to Speech
if exist ".venv-tts\ok.txt" goto start
echo Setting up text-to-speech (first time only, several GB)...
.venv\Scripts\python -m venv .venv-tts || goto fail
.venv-tts\Scripts\python -m pip install --upgrade pip || goto fail
.venv-tts\Scripts\python -m pip install -r requirements-tts.txt || goto fail
.venv-tts\Scripts\python -m pip install --no-deps https://github.com/huggingface/parler-tts/archive/refs/heads/main.zip || goto fail
echo ok> .venv-tts\ok.txt
:start
.venv-tts\Scripts\python -c "from sentencepiece import sentencepiece_model_pb2" >nul 2>&1 && goto run
echo Fixing package versions...
.venv-tts\Scripts\python -m pip install sentencepiece==0.2.3 protobuf==7.36.1 || goto fail
.venv-tts\Scripts\python -c "from sentencepiece import sentencepiece_model_pb2" || goto fail
:run
.venv-tts\Scripts\python tts_server.py || goto fail
pause
exit /b 0
:fail
echo Something failed. Copy the messages above and send them.
pause
exit /b 1

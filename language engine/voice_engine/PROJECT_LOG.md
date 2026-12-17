# Voice Engine: Project Log

Goal: offline STT and TTS for Tamil, Hindi, Telugu, Malayalam, Kannada and English, for a patient assistant (educational, not commercial). Laptop first (HP Victus, i5-12450H, 16 GB, RTX 3050 4 GB), Raspberry Pi 5 later.

Each entry: what you asked, what was done and given, what you do, what should happen.

## 1. Requirements and questions
- **You asked:** read the requirement file and ask questions before starting; laptop first.
- **Done:** read the document; noted that Indic-Speak is unlikely to fit in 4 GB VRAM.
- **Given:** 8 questions and an order of work (setup, STT, TTS, combine).
- **You do:** answer the questions.
- **Expected:** enough detail to start.

## 2. First microphone test
- **You asked:** (answers) patient speech, laptop mic, 3-5 s is fine, education only, no Hugging Face account, Tamil and English spoken well, some Hindi, no Telugu/Malayalam/Kannada speakers.
- **Done:** wrote a command-line mic test using Whisper large-v3-turbo. Syntax checked only.
- **Given:** `mic_test.py`, `requirements.txt`, setup commands.
- **You do:** install and run; report CUDA or CPU and the output.
- **Expected:** speech printed as JSON.

## 3. One-click setup and website
- **You asked:** `run.bat` that does everything and opens a local site.
- **Done:** built launcher and web page; tested with a stand-in model; fixed an audio library version clash (`av<17`).
- **Given:** `voice_engine.zip` (`run.bat`, `app.py`, `mic_test.py`, `index.html`, `requirements.txt`).
- **You do:** extract and double-click `run.bat`.
- **Expected:** browser opens at http://127.0.0.1:8000.

## 4. Installation output
- **You asked:** (pasted install messages).
- **Done:** checked them; the symlink and HF_TOKEN warnings are harmless.
- **Given:** explanation only.
- **You do:** wait for the model download.
- **Expected:** "Model ready on CUDA".

## 5. First working result, test samples, this log
- **You asked:** what next; keep a detailed log; continue.
- **Result seen:** Automatic mode detected Tamil (0.836). About 10 s of audio took 1.7 s. Hindi words were written in Tamil script, and some look wrong. One language is chosen for the whole recording.
- **Done:** added "Save as test sample"; started this log; checked IndicConformer access (gated on Hugging Face, needs a language code, covers Indian languages, so Whisper stays for English and detection).
- **Given:** `voice_engine_update.zip` (`app.py`, `index.html`, `PROJECT_LOG.md`).
- **You do:**
  1. Close the black window, extract the update over the old folder (replace files), run `run.bat`, refresh the page.
  2. Record about 20 samples with the box ticked and the exact sentence typed: 6 Tamil, 6 English, 4 Hindi, 4 Tamil-English. Use numbers, names, medicine-style words and made-up symptoms. Include some noisy ones.
  3. Create a Hugging Face account, open `ai4bharat/indic-conformer-600m-multilingual` and accept its terms. Do not share any token in chat.
  4. Send `tests/results.jsonl`.
- **Expected:** a `tests` folder with audio files and `results.jsonl`, giving a Whisper baseline.
- **Next:** run IndicConformer on the same audio and compare errors, speed and GPU memory.

## 6. STT kept as it is; model, sign-in and next plan
- **You asked:** keep speech-to-text unchanged; how it works and which model; what is done, what is next; why sign in and is it free.
- **Done:** checked Indic Parler-TTS: Apache-2.0 licence, gated on Hugging Face, model file 3.75 GB. No code changed.
- **Given:** explanation and this log.
- **Decision:** STT stays on Whisper large-v3-turbo (faster-whisper). The sample recording and IndicConformer comparison from entry 5 are paused, so accuracy is not yet measured. Known issue: mixed Tamil-Hindi speech was written in Tamil script with some wrong words.
- **You do:** create a free Hugging Face account and accept access terms for `ai4bharat/indic-parler-tts`. Keep any token private.
- **Expected:** access granted, so the TTS model can be downloaded.
- **Next:** text-to-speech for the six languages, added as a separate part of the website; test GPU memory and speed.

## 7. Hugging Face access and model download
- **You asked:** signed in to Hugging Face; what to do next.
- **Done:** wrote the access, token and download steps. No code changed.
- **Given:** steps and commands (below).
- **You do:**
  1. Accept the terms on the `ai4bharat/indic-parler-tts` page.
  2. Create a token of type **Read** at Settings > Access Tokens. Do not share it.
  3. In PowerShell: `cd "D:\k-hacks\language engine\voice_engine"`, then `.venv\Scripts\hf auth login`, then `.venv\Scripts\hf download ai4bharat/indic-parler-tts --local-dir models\indic-parler-tts`
- **Expected:** `models\indic-parler-tts` contains `model.safetensors` (about 3.75 GB).
- **Next:** set up text-to-speech and add it to the website.

## 8. Which Hugging Face model to open
- **You asked:** (search screenshot) which one to choose, and whether it is for STT or TTS.
- **Done:** identified the correct entry. No code changed.
- **Given:** choose `ai4bharat/indic-parler-tts` under Models (not `-pretrained`, not Spaces). It is text-to-speech.
- **You do:** open it, accept the access terms, then follow the steps in entry 7.
- **Expected:** access granted and the download works.

## 9. Creating the access token
- **You asked:** (token page screenshot) what to do from here.
- **Done:** checked the settings: Fine-grained with the Read-Only preset can read gated repos you have access to, which is enough.
- **Given:** create the token, copy it, log in and download (entry 7).
- **You do:** scroll down, click Create token, copy it, run `hf auth login`, then `hf download`.
- **Expected:** login succeeds and the model downloads.

## 10. Login worked, model access not yet approved
- **You asked:** (PowerShell screenshot; a token was also pasted in chat).
- **Done:** read the output. Login succeeded; the download was refused because access to the model is not approved yet. The token is not recorded in this log.
- **Given:** steps to replace the exposed token and request access.
- **You do:** delete the shared token, create a new Read-Only one, accept the terms on the model page, check Settings > Gated Repositories, then run `hf auth login` and `hf download` again.
- **Expected:** the download completes with all files.

## 11. Text-to-speech built
- **You asked:** (download finished) do the next step.
- **Done:** built text-to-speech with Indic Parler-TTS in its own environment (`.venv-tts`) and page (port 8001), so speech-to-text is unchanged. Tested the server with a stand-in model; the TTS packages imported on Linux. Not tested: Windows install, real model, GPU, voice quality.
- **Given:** `tts_update.zip` (`run_tts.bat`, `tts_server.py`, `tts.html`, `requirements-tts.txt`). Voices: Jaya (ta), Mary (en), Divya (hi), Lalitha (te), Anjali (ml), Suresh (kn).
- **You do:** close the speech-to-text window, extract into `voice_engine`, run `run_tts.bat` with internet on. Delete the token shared in chat if not done.
- **Expected:** http://127.0.0.1:8001 opens and speaks the typed text. Note the time taken and any errors.
- **Next:** check voice quality and speed, then combine STT and TTS behind one Python interface.

## 12. Fixed text-to-speech startup error
- **You asked:** (two screenshots) what happened, and fix it.
- **Cause:** `sentencepiece` needs a new `protobuf`, but `descript-audiotools` asks for an old one (3.19), so the tokenizer could not load. The long config printout is normal.
- **Done:** reproduced the error, then tested `sentencepiece 0.2.3` with `protobuf 7.36.1`: the tokenizer loads. Full model not tested here.
- **Given:** `tts_fix.zip` (`run_tts.bat`, `requirements-tts.txt`).
- **You do:** extract over the old files and run `run_tts.bat` with internet on.
- **Expected:** it repairs the packages, then opens http://127.0.0.1:8001. A pip warning about `descript-audiotools` and protobuf is expected.

## 13. External Zebronics mic and voice adjustments
- **You asked:** use the external Zebronics mic; models work but need improvement.
- **Done:** added a microphone list to the STT page (selects a device with "Zeb" in its name) and a Noise reduction switch (off by default). Added voice and speed choices to TTS and a more detailed voice description. No model was retrained. Checked page scripts and TTS server with a stand-in model; not tested with the real mic or model.
- **Given:** `mic_voice_update.zip` (`index.html`, `tts.html`, `tts_server.py`).
- **You do:** extract over the old files, restart, check the mic name, record the same sentences with noise reduction off and on. Try both voices.
- **Expected:** the Zebronics mic is used. Any accuracy or voice improvement must be confirmed by your listening and tests.
- **Next:** collect wrong examples to decide whether fine-tuning is needed.

## 14. Text-to-speech speed
- **You asked:** it works but takes a long time; optimise (assumed to mean TTS).
- **Done:** confirmed SDPA speed-up is already the model default. Added: play each part as soon as it is ready, instant replay of repeated sentences, a GPU memory check. Total generation time for new text is not expected to drop. Checked with a stand-in model only.
- **Given:** `tts_speed.zip` (`tts.html`, `tts_server.py`).
- **You do:** close the STT window, plug in the charger, extract, run `run_tts.bat`, and report "First audio after" and "all done" times plus free GPU memory.
- **Expected:** sound starts sooner for multi-sentence text; repeats are instant.

## 15. Fast voice added (generation took 42.5 s)
- **You asked:** (screenshot) processing takes almost a minute.
- **Result seen:** Parler took 42.5 s for 3.6 s of Hindi speech. The page shown was the old version. Cause of the slowness not yet confirmed (possibly GPU memory or power).
- **Done:** added a Fast engine (MMS-TTS, small models on CPU, licence CC-BY-NC 4.0, non-commercial). Parler stays as "Natural" and loads only when chosen. Fast mode rejects digits and mixed scripts. Tested with stand-in models only.
- **Given:** `tts_fast.zip` (`tts_server.py`, `tts.html`).
- **You do:** close all voice windows, extract, run `run_tts.bat` with internet on, test Fast with the same Hindi sentence.
- **Expected:** much shorter generation time; voice likely less natural. Exact time to be measured.

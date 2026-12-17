"""Bridge to the offline voice_engine STT (Whisper large-v3-turbo) and TTS (MMS Tamil/English) servers."""
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

from .config import CONFIG, Config

_ONES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def sanitize_for_fast_tts(text: str, language: str) -> str:
    """Keep text compliant with tts_server.py's fast-voice character rules (no digits, single script)."""
    t = (text or "").strip()
    if not t:
        return ""
    if language == "en":
        def _num(m):
            n = int(m.group(0))
            return _ONES[n] if 0 <= n < len(_ONES) else " ".join(_ONES[int(d)] for d in m.group(0))
        t = re.sub(r"\d+", _num, t)
        t = re.sub(r"[^\x00-\x7f\u2018\u2019\u201c\u201d]", " ", t)
    elif language == "ta":
        t = re.sub(r"[A-Za-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


class VoiceBridge:
    """Manages optional background voice_engine STT (8006) & TTS (8007) worker processes."""

    def __init__(self, cfg: Config = CONFIG):
        self.cfg = cfg
        self._stt_proc = None
        self._tts_proc = None
        self._lock = threading.Lock()
        self._stt_err = None
        self._tts_err = None

    @property
    def stt_url(self) -> str:
        return f"http://127.0.0.1:{self.cfg.voice_stt_port}"

    @property
    def tts_url(self) -> str:
        return f"http://127.0.0.1:{self.cfg.voice_tts_port}"

    def _probe(self, url: str, timeout: float = 0.7) -> dict | None:
        try:
            with urllib.request.urlopen(url + "/health", timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            return None

    def start(self):
        if not self.cfg.voice_auto_start:
            return
        threading.Thread(target=self._ensure_running, daemon=True).start()

    def _ensure_running(self):
        ve = self.cfg.voice_engine_dir
        if not ve.exists():
            self._stt_err = f"voice_engine directory not found: {ve}"
            self._tts_err = self._stt_err
            return

        with self._lock:
            # 1) Start Whisper STT worker on configured port (8006) if not already running
            stt_py = ve / ".venv" / "Scripts" / "python.exe"
            if self._probe(self.stt_url) is None:
                if stt_py.exists() and (ve / "app.py").exists():
                    env = os.environ.copy()
                    env["VOICE_PORT"] = str(self.cfg.voice_stt_port)
                    env["VOICE_HEADLESS"] = "1"
                    try:
                        self._stt_proc = subprocess.Popen(
                            [str(stt_py), "app.py"],
                            cwd=str(ve),
                            env=env,
                        )
                    except Exception as e:
                        self._stt_err = str(e)
                else:
                    self._stt_err = "voice_engine/.venv or app.py missing"

            # 2) Start MMS fast TTS worker only when explicitly enabled (browser speechSynthesis is instant)
            if self.cfg.voice_tts_enabled:
                tts_py = ve / ".venv-tts" / "Scripts" / "python.exe"
                if self._probe(self.tts_url) is None:
                    if tts_py.exists() and (ve / "tts_server.py").exists():
                        env = os.environ.copy()
                        env["VOICE_TTS_PORT"] = str(self.cfg.voice_tts_port)
                        env["VOICE_TTS_LANGS"] = "en,ta"
                        env["VOICE_HEADLESS"] = "1"
                        try:
                            self._tts_proc = subprocess.Popen(
                                [str(tts_py), "tts_server.py"],
                                cwd=str(ve),
                                env=env,
                            )
                        except Exception as e:
                            self._tts_err = str(e)
                    else:
                        self._tts_err = "voice_engine/.venv-tts or tts_server.py missing"

    def stop(self):
        with self._lock:
            for proc in (self._stt_proc, self._tts_proc):
                if proc is not None and proc.poll() is None:
                    try:
                        proc.terminate()
                        proc.wait(timeout=3)
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass
            self._stt_proc = None
            self._tts_proc = None

    def status(self) -> dict:
        stt = self._probe(self.stt_url)
        tts = self._probe(self.tts_url) if self.cfg.voice_tts_enabled else None
        return {
            "stt": {
                "ready": bool(stt and stt.get("ready")),
                "model": stt.get("model") if stt else None,
                "url": self.stt_url,
                "starting": self._stt_proc is not None and self._stt_proc.poll() is None and not (stt and stt.get("ready")),
                "error": self._stt_err,
            },
            "tts": {
                "mode": "server" if self.cfg.voice_tts_enabled else "browser",
                "ready": True if not self.cfg.voice_tts_enabled else bool(tts and tts.get("fast_langs")),
                "langs": ["en", "ta"] if not self.cfg.voice_tts_enabled else (tts.get("fast_langs") if tts else []),
                "url": self.tts_url,
                "starting": self.cfg.voice_tts_enabled and self._tts_proc is not None and self._tts_proc.poll() is None and not tts,
                "error": self._tts_err,
            },
        }

    def transcribe(self, audio_bytes: bytes, language: str = "") -> dict:
        """Forward recorded audio to voice_engine STT and return its parsed JSON response."""
        q = f"?language={language}" if language in ("en", "ta", "hi", "te", "ml", "kn") else ""
        req = urllib.request.Request(
            f"{self.stt_url}/transcribe{q}",
            data=audio_bytes,
            headers={"X-Voice": "1", "Content-Type": "application/octet-stream"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.URLError as e:
            return {
                "status": "error",
                "task": "speech_to_text",
                "error": {"code": "STT_UNAVAILABLE", "message": f"Speech model is still starting or unavailable ({e.reason})."},
            }

    def speak(self, text: str, language: str = "en") -> dict:
        """Synthesize English or Tamil speech via voice_engine fast MMS-TTS."""
        lang = "ta" if language == "ta" else "en"
        clean = sanitize_for_fast_tts(text, lang)
        if not clean:
            return {"status": "error", "error": {"code": "EMPTY_TEXT", "message": "Nothing to speak"}}
        payload = json.dumps({"text": clean, "language": lang, "mode": "fast"}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.tts_url}/speak",
            data=payload,
            headers={"X-Voice": "1", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                res = json.loads(r.read().decode("utf-8"))
                if res.get("status") == "success" and res.get("audio", {}).get("path"):
                    wav_name = res["audio"]["path"].split("/")[-1]
                    res["audio"]["url"] = f"/api/voice/tts_audio/{wav_name}"
                return res
        except Exception as e:
            return {"status": "error", "error": {"code": "TTS_UNAVAILABLE", "message": str(e)}}

    def fetch_tts_audio(self, wav_name: str) -> bytes | None:
        if not re.fullmatch(r"\d+\.wav", wav_name or ""):
            return None
        try:
            with urllib.request.urlopen(f"{self.tts_url}/tts_output/{wav_name}", timeout=10) as r:
                return r.read()
        except Exception:
            return None

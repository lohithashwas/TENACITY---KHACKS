"""Local text-to-speech test page. Separate from speech-to-text."""
import json, os, re, time, wave, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
MODEL = ROOT / "models" / "indic-parler-tts"
OUT = ROOT / "tts_output"
PORT = int(os.environ.get("VOICE_TTS_PORT", "8001"))
HEADLESS = os.environ.get("VOICE_HEADLESS", "") == "1"
HOSTS = (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
VOICES = {"ta": ["Jaya", "Kavitha"], "en": ["Mary", "Thoma"], "hi": ["Divya", "Rohit"],
          "te": ["Lalitha", "Prakash"], "ml": ["Anjali", "Harish"], "kn": ["Suresh", "Anu"]}
PACES = {"slow": "slowly and clearly", "normal": "clearly at a moderate pace", "fast": "slightly fast"}
SCRIPTS = {"ta": "\u0b80-\u0bff", "hi": "\u0900-\u097f", "te": "\u0c00-\u0c7f",
           "ml": "\u0d00-\u0d7f", "kn": "\u0c80-\u0cff", "en": "A-Za-z"}
engine = None
cache = {}  # repeated sentences are returned at once


MMS = {"ta": "tam", "en": "eng", "hi": "hin", "te": "tel", "ml": "mal", "kn": "kan"}
fast = {}


def load_fast():
    """Small MMS voices. They run on the CPU and download once."""
    from transformers import AutoTokenizer, VitsModel
    wanted = [x.strip() for x in os.environ.get("VOICE_TTS_LANGS", ",".join(MMS)).split(",") if x.strip() in MMS]
    for lang in wanted:
        code = MMS[lang]
        name, cache_dir = f"facebook/mms-tts-{code}", str(ROOT / "models")
        print(f"Loading fast voice: {lang}")
        try:
            fast[lang] = tuple(c.from_pretrained(name, cache_dir=cache_dir, local_files_only=True)
                               for c in (VitsModel, AutoTokenizer))
        except OSError:
            fast[lang] = tuple(c.from_pretrained(name, cache_dir=cache_dir)
                               for c in (VitsModel, AutoTokenizer))


def synthesize_fast(text, language):
    import torch
    start = time.time()
    model, tok = fast[language]
    with torch.no_grad():
        audio = model(**tok(text, return_tensors="pt")).waveform[0].numpy()
    return save(audio, model.config.sampling_rate, language, "mms-tts", "default", start)


def save(audio, rate, language, model_name, voice, start):
    import numpy as np
    OUT.mkdir(exist_ok=True)
    name = f"{time.time_ns()}.wav"
    with wave.open(str(OUT / name), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return {"status": "success", "task": "text_to_speech", "language": language,
            "audio": {"format": "wav", "path": f"tts_output/{name}",
                      "duration_ms": int(len(audio) / rate * 1000)},
            "metadata": {"model": model_name, "voice": voice,
                         "generation_time_ms": int((time.time() - start) * 1000)},
            "error": None}


def load():
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    print(f"Loading voice model on {device.upper()}...")
    model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL, torch_dtype=dtype).to(device)
    tok = AutoTokenizer.from_pretrained(MODEL)
    name = model.config.text_encoder._name_or_path
    cache = str(ROOT / "models")
    try:
        desc = AutoTokenizer.from_pretrained(name, cache_dir=cache, local_files_only=True)
    except OSError:
        desc = AutoTokenizer.from_pretrained(name, cache_dir=cache)
    if device == "cuda":
        free, total = torch.cuda.mem_get_info()
        print(f"GPU memory free: {free / 1e9:.1f} of {total / 1e9:.1f} GB")
        if free < 0.5e9:
            print("WARNING: GPU memory is nearly full. Close other GPU programs, or speech will be very slow.")
    return model, tok, desc, device


def synthesize(text, language, voice, pace):
    import numpy as np
    model, tok, desc, device = engine
    start = time.time()
    style = (f"{voice} speaks {PACES[pace]} in a calm, natural tone. The recording is of very "
             "high quality, with the voice close up and no background noise.")
    d = desc(style, return_tensors="pt").to(device)
    parts = []
    # One sentence at a time: long input can get cut off.
    for sentence in filter(str.strip, re.split(r"(?<=[.!?\u0964])\s+", text)):
        p = tok(sentence, return_tensors="pt").to(device)
        out = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                             prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        parts.append(out.cpu().float().numpy().reshape(-1))
    return save(np.concatenate(parts), model.config.sampling_rate, language,
                "indic-parler-tts", voice, start)


def fail(code, message):
    return {"status": "error", "task": "text_to_speech", "error": {"code": code, "message": message}}


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") in HOSTS:
            if self.path == "/":
                return self.send((ROOT / "tts.html").read_bytes(), "text/html; charset=utf-8")
            if self.path == "/health":
                return self.send(json.dumps({"status": "ok", "fast_langs": sorted(fast.keys())}).encode("utf-8"))
            match = re.fullmatch(r"/tts_output/(\d+\.wav)", self.path)
            if match and (OUT / match[1]).is_file():
                return self.send((OUT / match[1]).read_bytes(), "audio/wav")
        self.send(b"{}", code=404)

    def do_POST(self):
        global engine
        size = int(self.headers.get("Content-Length", 0))
        if (self.headers.get("Host") not in HOSTS or self.headers.get("X-Voice") != "1"
                or not 0 < size < 10_000):
            return self.send(b"{}", code=400)
        try:
            data = json.loads(self.rfile.read(size))
            text, lang = data["text"].strip(), data["language"]
            if lang not in VOICES:
                result = fail("LANGUAGE_NOT_SUPPORTED", "Choose one of the six languages.")
            elif not re.search(f"[{SCRIPTS[lang]}]", text):
                result = fail("LANGUAGE_MISMATCH", "Type the text in the script of the chosen language.")
            else:
                voice = data.get("voice") if data.get("voice") in VOICES[lang] else VOICES[lang][0]
                pace = data.get("pace") if data.get("pace") in PACES else "normal"
                natural = data.get("mode") == "natural"
                key = (natural, text, lang, voice, pace)
                wrong = r"\d" if lang != "en" else r"\d|[^\x00-\x7f\u2018\u2019\u201c\u201d]"
                if lang != "en":
                    wrong += "|[A-Za-z]"
                if key in cache:
                    result = cache[key]
                elif natural:
                    if engine is None:
                        engine = load()
                    result = cache[key] = synthesize(text, lang, voice, pace)
                elif re.search(wrong, text):
                    # The fast voice silently skips these, which is unsafe for doses.
                    result = fail("UNSUPPORTED_CHARACTERS",
                                  "Fast voice: write numbers as words and use one script only.")
                else:
                    result = cache[key] = synthesize_fast(text, lang)
        except Exception as exc:
            print("Error:", exc)
            result = fail("INFERENCE_FAILED", str(exc))
        self.send(json.dumps(result, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    for old in OUT.glob("*.wav"):  # generated audio is temporary
        old.unlink()
    load_fast()
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    print(f"Open {url}  (keep this window open)")
    if not HEADLESS:
        webbrowser.open(url)
    server.serve_forever()

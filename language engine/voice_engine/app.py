"""Local test website. Runs only on this laptop; audio is never saved."""
import io, json, os, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import mic_test as engine

MODEL_NAME = "large-v3-turbo"
PORT = int(os.environ.get("VOICE_PORT", "8000"))
HEADLESS = os.environ.get("VOICE_HEADLESS", "") == "1"
PAGE = Path(__file__).parent / "index.html"
lock = threading.Lock()
model = None


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local_only(self):
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if self.local_only() and self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html")
        elif self.local_only() and self.path == "/health":
            self.send(200, json.dumps({"status": "ok", "model": MODEL_NAME, "ready": model is not None}).encode("utf-8"))
        else:
            self.send(404, b"{}")

    def do_POST(self):
        url = urlparse(self.path)
        size = int(self.headers.get("Content-Length", 0))
        # The custom header stops other websites from posting to this server.
        if (not self.local_only() or url.path != "/transcribe"
                or self.headers.get("X-Voice") != "1" or not 0 < size < 25_000_000):
            return self.send(400, b"{}")
        language = parse_qs(url.query).get("language", [None])[0]
        if language not in engine.LANGS:
            language = None
        try:
            from faster_whisper.audio import decode_audio
            audio = decode_audio(io.BytesIO(self.rfile.read(size)), sampling_rate=engine.RATE)
            with lock:
                result = engine.transcribe(model, MODEL_NAME, audio, language)
        except Exception as exc:
            print("Error:", exc, file=sys.stderr)
            result = {"status": "error", "task": "speech_to_text",
                      "error": {"code": "INFERENCE_FAILED", "message": str(exc)}}
        self.send(200, json.dumps(result, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *args):
        pass


def ensure_model():
    from faster_whisper import download_model
    try:
        download_model(MODEL_NAME, cache_dir=str(engine.MODEL_DIR), local_files_only=True)
    except Exception:
        print("Downloading the speech model (first time only)...")
        download_model(MODEL_NAME, cache_dir=str(engine.MODEL_DIR))


if __name__ == "__main__":
    engine.add_nvidia_dlls()
    ensure_model()
    model = engine.load_model(MODEL_NAME, offline=True)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    print(f"Open {url}  (keep this window open; close it to stop)")
    if not HEADLESS:
        webbrowser.open(url)
    server.serve_forever()

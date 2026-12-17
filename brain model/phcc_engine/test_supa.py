import json, os, tempfile, threading, unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import open_db, build_record
from reports import render
import supa

JOBS = [
 {"id": "j1", "status": "completed", "input_label": "external_eye", "image_path": "u1/eye.jpg", "created_at": "2026-12-17T20:20:20.81138+00",
  "confidence": 68.09, "model_name": "external_eye_convnext_v2", "processed_at": "2026-12-17T20:20:28.47933+00", "metadata": {"patient_id": "P777"},
  "result": {"probabilities": {"eyelid": 11.64, "normal": 68.09, "cataract": 10.0, "conjunctivitis": 10.27}}},
 {"id": "j2", "status": "completed", "input_label": "tongue", "image_path": "u1/tongue", "created_at": "2026-12-17 16:46:48.714301+00",
  "confidence": 95.67, "model_name": "tongue_dinov2", "result": {"detected": ["Black Tongue Coating", "Purple Tongue"]}},
 {"id": "j3", "status": "pending", "input_label": "wound", "image_path": "u1/w.jpg", "created_at": "2026-12-17T20:41:03.750236+00:00", "result": None},
 {"id": "j4", "status": "completed", "input_label": "skin", "image_path": "u1/old.jpg", "created_at": "2026-11-01T10:00:00+00:00", "result": {"probabilities": {"Eczema": 90}}}]

class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, kind="application/json"):
        self.send_response(code); self.send_header("Content-Type", kind); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ok = self.headers.get("apikey") == "KEY" and body["password"] == "pw"
        self.send(200, b'{"access_token":"TOKEN"}') if ok else self.send(400, b'{"error":"bad login"}')
    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer TOKEN":
            return self.send(401, b"{}")
        if self.path.startswith("/rest/v1/prediction_jobs"):
            return self.send(200, json.dumps(JOBS).encode())
        if self.path.startswith("/storage/v1/object/authenticated/medical-images/u1/"):
            png = self.path.endswith("tongue")
            return self.send(200, (b"\x89PNG\r\n\x1a\n" if png else b"\xff\xd8\xff\xe0") + b"0" * 20, "image/png")
        self.send(404, b"{}")

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        os.environ.update(SUPABASE_URL=f"http://127.0.0.1:{cls.server.server_port}", SUPABASE_PUBLISHABLE_KEY="KEY",
                          SUPABASE_USER_EMAIL="a@b.c", SUPABASE_USER_PASSWORD="pw")
    @classmethod
    def tearDownClass(cls): cls.server.shutdown()

    def client(self):
        c = supa.Client(); c.login(); return c
    def fetch(self):
        with tempfile.TemporaryDirectory() as d:
            case = supa.fetch_case({"patient_id": "P001", "age": 58}, 48, self.client(), d, datetime(2026, 12, 18, 2, tzinfo=timezone.utc))
            record = build_record(case, open_db())
            return case, record, render(record, "doctor")

    def test_results_images_and_notes(self):
        case, record, html = self.fetch()
        self.assertEqual(set(case["results"]), {"external_eye", "tongue"})  # old skin job and pending wound left out
        self.assertEqual(case["patient_id"], "P777")
        self.assertIn("data:image/jpeg", html); self.assertIn("data:image/png", html)
        self.assertIn("wound: latest job is pending", record["missing"])
        self.assertIn("external_eye_convnext_v2", html)
    def test_bad_password(self):
        os.environ["SUPABASE_USER_PASSWORD"] = "wrong"
        try:
            with self.assertRaises(RuntimeError): self.client()
        finally:
            os.environ["SUPABASE_USER_PASSWORD"] = "pw"
    def test_timestamps(self):
        self.assertEqual(supa.parse_ts("2026-12-17T20:20:20.81138+00").microsecond, 811380)
    def test_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env"); open(p, "w").write("X_TEST_PW='a b#c'\n")
            supa.load_env(p); self.assertEqual(os.environ["X_TEST_PW"], "a b#c")

unittest.main()

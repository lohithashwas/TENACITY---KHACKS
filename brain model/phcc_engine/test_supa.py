import json, os, tempfile, threading, unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import open_db, build_record
from reports import render
import supa, vitals, insight
import urllib.parse
from insight import evaluate

VITALS = {
 "Temperature": [{"id": 1, "temperature_c": 44.55, "temperature_f": 112.19, "raw_value": 4455, "status": "OK", "created_at": "2026-12-17T15:23:21.204025+00:00"}],
 "band_data": [{"id": 9, "stress": 4, "spo2": 98, "ecg": 1541.61, "created_at": "2026-12-17T21:08:11.282811+00:00"}],
 "glucose": [{"id": 1, "datetime": "2025-09-03 16:54:02", "mg_dl": 109, "mmol_l": 6.05}, {"id": 2, "datetime": "2025-09-10 11:08:30", "mg_dl": 86, "mmol_l": 4.77}],
 "bp": [{"sys": 100, "dia": 73, "hr": 75}, {"sys": 125, "dia": 84, "hr": 88}]}
def turn(i, iid, n, cat, cats, exams, answered, created, choice=None):
    return {"id": i, "interview_id": iid, "patient_id": "0001", "turn_index": n, "category": cat, "question_en": f"Question {n}",
            "patient_reply": "reply", "choice_id": choice, "matched_categories": cats, "recommended_exams": exams,
            "emergency_escalated": False, "answered_at": answered, "created_at": created}
CONV = [turn("a", "2da3f9eadbf3", 3, "eye_context", ["eye", "allergy"], ["eye"], "2026-12-17T21:44:54+00", "2026-12-17T21:44:56.128018+00"),
        turn("b", "44e65c5cd78f", 1, "main_complaint", [], ["breathing", "oral", "eye", "ecg"], "2026-12-17T21:44:04+00", "2026-12-17T21:44:06.502231+00"),
        turn("c", "2da3f9eadbf3", 1, "main_complaint", ["eye", "allergy"], ["allergy"], "2026-12-17T21:44:30+00", "2026-12-17T21:44:32.023425+00", "c_allergy"),
        turn("d", "2da3f9eadbf3", 2, "eye_which", ["eye", "allergy"], ["eye"], "2026-12-17T21:44:43+00", "2026-12-17T21:44:44.910501+00", "ew2")]

def table_rows(table, q):
    if table == "conversation_messages":
        data = list(CONV)
        if "interview_id" in q:
            data = sorted((r for r in data if "eq." + r["interview_id"] == q["interview_id"][0]), key=lambda r: r["turn_index"])
        else:
            data = sorted(data, key=lambda r: r["created_at"], reverse=True)[:1]
        return data
    data = list(VITALS[table])
    if q.get("order"):
        col = q["order"][0].split(".")[0]
        if col not in data[0]:
            return None
        data.sort(key=lambda r: r[col], reverse=True)
    return data

JOBS = [
 {"id": "j1", "status": "completed", "input_label": "external_eye", "image_path": "u1/eye.jpg", "created_at": "2026-12-17T20:20:20.81138+00",
  "confidence": 68.09, "model_name": "external_eye_convnext_v2", "processed_at": "2026-12-17T20:20:28.47933+00", "metadata": {"patient_id": "P777"},
  "result": {"probabilities": {"eyelid": 11.64, "normal": 68.09, "cataract": 10.0, "conjunctivitis": 10.27}}},
 {"id": "j2", "status": "completed", "input_label": "tongue", "image_path": "u1/tongue", "created_at": "2026-12-17 16:46:48.714301+00",
  "confidence": 95.67, "model_name": "tongue_dinov2", "result": {"detected": ["Black Tongue Coating", "Purple Tongue"]}},
 {"id": "j3", "status": "pending", "input_label": "wound", "image_path": "u1/w.jpg", "created_at": "2026-12-17T20:41:03.750236+00:00", "result": None},
 {"id": "j4", "status": "completed", "input_label": "skin", "image_path": "u1/old.jpg", "created_at": "2026-11-01T10:00:00+00:00", "result": {"probabilities": {"Eczema": 90}}}]

class Fake(BaseHTTPRequestHandler):
    saved_reports = []
    def log_message(self, *a): pass
    def send(self, code, body, kind="application/json"):
        self.send_response(code); self.send_header("Content-Type", kind); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if url.path.startswith("/rest/v1/patient_reports"):
            if self.headers.get("apikey") != "VKEY":
                return self.send(401, b"{}")
            Fake.saved_reports.append(body)
            return self.send(201, json.dumps([{"id": "rep-1", "condition_level": body["condition_level"]}]).encode())
        ok = self.headers.get("apikey") == "KEY" and body["password"] == "pw"
        self.send(200, b'{"access_token":"TOKEN"}') if ok else self.send(400, b'{"error":"bad login"}')
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        table = urllib.parse.unquote(url.path.rsplit("/", 1)[-1])
        if url.path.startswith("/rest/v1/") and (table in VITALS or table == "conversation_messages"):
            if self.headers.get("apikey") != "VKEY":
                return self.send(401, b"{}")
            rows = table_rows(table, urllib.parse.parse_qs(url.query))
            return self.send(400, b"{}") if rows is None else self.send(200, json.dumps(rows).encode())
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
                          SUPABASE_USER_EMAIL="a@b.c", SUPABASE_USER_PASSWORD="pw", VITALS_URL=f"http://127.0.0.1:{cls.server.server_port}", VITALS_KEY="VKEY")
    @classmethod
    def tearDownClass(cls): cls.server.shutdown()

    def client(self):
        c = supa.Client(); c.login(); return c
    def fetch(self):
        with tempfile.TemporaryDirectory() as d:
            case = supa.fetch_case({"patient_id": None, "age": 58}, 48, self.client(), d, datetime(2026, 12, 18, 2, tzinfo=timezone.utc))
            record = build_record(case, open_db())
            return case, record, render(record, "doctor")

    def test_results_images_and_notes(self):
        case, record, html = self.fetch()
        self.assertEqual(set(case["results"]), {"external_eye", "tongue"})  # old skin job and pending wound left out
        self.assertEqual(case["patient_id"], "P777")
        self.assertIn("data:image/jpeg", html); self.assertIn("data:image/png", html)
        self.assertIn("wound: latest job is pending", record["missing"])
        self.assertIn("external_eye_convnext_v2", html)
    def live(self):
        with tempfile.TemporaryDirectory() as d:
            case = supa.fetch_case({"patient_id": None}, 48, self.client(), d, datetime(2026, 12, 18, 2, tzinfo=timezone.utc))
            case = vitals.add_patient_data(case, 120)
            record = build_record(case, open_db())
            return case, record, {w: render(record, w) for w in ("doctor", "healthcare worker", "patient")}

    def test_interview_and_vitals_matching(self):
        case, record, pages = self.live()
        self.assertEqual(case["patient_id"], "0001")
        self.assertEqual(case["interview"]["categories"], ["eye", "allergy"])
        self.assertEqual(case["interview"]["exams"], ["allergy", "eye"])
        v = case["vitals"]
        self.assertTrue(v["band"]["matched"]); self.assertEqual(v["band"]["gap_min"], 37)
        self.assertFalse(v["temperature"]["matched"]); self.assertFalse(v["glucose"]["matched"])
        self.assertEqual(v["glucose"]["row"]["mg_dl"], 86)          # latest by its own date
        self.assertIsNone(v["bp"]["matched"]); self.assertEqual(v["bp"]["row"]["sys"], 125)  # no time column: last row

    def test_insights_and_pages(self):
        case, record, pages = self.live()
        status = {c["name"]: c["status"] for c in record["checks"]}
        self.assertEqual(status["Temperature"], "not current"); self.assertEqual(status["SpO2"], "normal")
        texts = " ".join(i["text"] for i in record["insights"]).lower()
        self.assertIn("stage 1 hypertension", texts)
        self.assertIn("interview", texts); self.assertIn("top label is 'normal'", texts)
        self.assertIn("#1b7f4b", pages["doctor"]); self.assertIn("American Heart Association", pages["doctor"])
        self.assertNotIn("68.09", pages["patient"]); self.assertNotIn("Previous records", pages["patient"])
        self.assertIn("Usual range", pages["patient"])

    def test_rules(self):
        self.assertEqual(list(evaluate("temperature", {"temperature_c": 44.55}))[0]["status"], "check device")
        self.assertEqual(list(evaluate("temperature", {"temperature_c": 38.4}))[0]["status"], "attention")
        self.assertEqual(insight.bp_class(181, 90), "severe hypertension"); self.assertEqual(insight.bp_class(118, 79), "normal")
        self.assertEqual(insight.bp_class(125, 70), "elevated"); self.assertEqual(insight.bp_class(125, 84), "stage 1 hypertension")
        self.assertEqual(list(evaluate("band", {"spo2": 93}))[0]["status"], "attention")

    def test_not_configured_and_denied(self):
        keep = os.environ.pop("VITALS_KEY")
        try:
            self.assertIn("not configured", vitals.add_patient_data({"results": {}})["notes"][0])
            os.environ["VITALS_KEY"] = "WRONG"
            case = vitals.add_patient_data({"results": {}})
            self.assertTrue(any("401" in n and "read policy" in n for n in case["notes"]))
        finally:
            os.environ["VITALS_KEY"] = keep

    def test_bad_password(self):
        os.environ["SUPABASE_USER_PASSWORD"] = "wrong"
        try:
            with self.assertRaisesRegex(RuntimeError, "400 for /auth/v1/token: bad login"): self.client()
        finally:
            os.environ["SUPABASE_USER_PASSWORD"] = "pw"
    def test_timestamps(self):
        self.assertEqual(supa.parse_ts("2026-12-17T20:20:20.81138+00").microsecond, 811380)
    def test_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            with open(p, "w") as fh: fh.write("X_TEST_PW='a b#c'\n")
            supa.load_env(p); self.assertEqual(os.environ["X_TEST_PW"], "a b#c")

    def test_report_renaming_non_critical_critical_and_supabase_store(self):
        _, record, pages = self.live()
        self.assertIn("Doctor&#x27;s Diagnosis Report", pages["doctor"])
        self.assertIn("AI Insights Report", pages["healthcare worker"])
        self.assertIn("Patient Interaction Summary Report", pages["patient"])
        self.assertEqual(record["condition_level"], "non_critical")
        self.assertIn("NON-CRITICAL", pages["patient"])
        self.assertIn("Trusted source:", pages["patient"])

        Fake.saved_reports.clear()
        saved = vitals.save_report_to_supabase(record, pages)
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(Fake.saved_reports[0]["condition_level"], "non_critical")

        # Now test CRITICAL case (severe hypertension BP > 180 or emergency interview)
        crit_case = {
            "patient_id": "P-CRIT",
            "exam_date": "2026-12-18",
            "results": {"burn_injury": {"scores": {"2nd degree burn": 88, "normal": 5}}},
            "vitals": {"bp": {"row": {"sys": 190, "dia": 122, "hr": 115}, "time": None, "gap_min": None, "matched": None}},
        }
        db = open_db()
        db.execute("INSERT INTO records VALUES('P-CRIT','diagnosis','Hypertension','Stage 2','2026-12-01','confirmed','clinic')")
        db.execute("INSERT INTO records VALUES('P-CRIT','diagnosis','Asthma','Mild','2024-06-15','confirmed','clinic')")
        db.execute("INSERT INTO records VALUES('OTHER-USER','diagnosis','Ignore Me','X','2026-12-15','confirmed','clinic')")
        crit_rec = build_record(crit_case, db)
        self.assertEqual(crit_rec["condition_level"], "critical")
        doc_html = render(crit_rec, "doctor")
        pat_html = render(crit_rec, "patient")
        self.assertIn("CRITICAL CONDITION", doc_html)
        self.assertIn("Is this AI conclusion correct", doc_html)
        self.assertIn("Doctor Note:", doc_html)
        self.assertIn("Doctor Review Summary", pat_html)
        self.assertIn("_pollSupaReview", pat_html)
        self.assertIn("Latest / Most Recent History (Priority):", doc_html)
        self.assertIn("Past History Gist (1 earlier):", doc_html)
        self.assertNotIn("Ignore Me", doc_html)

        saved_crit = vitals.save_report_to_supabase(crit_rec, {"doctor": doc_html, "patient": "", "healthcare worker": ""})
        self.assertEqual(saved_crit["status"], "saved")
        self.assertEqual(Fake.saved_reports[1]["condition_level"], "critical")

    def test_person_id_matching_and_isolation(self):
        self.assertTrue(supa.same_person("XXXX XXXX 0588", "563904440588"))
        self.assertFalse(supa.same_person("XXXX XXXX 0588", "563904440999"))
        with tempfile.TemporaryDirectory() as d:
            case = supa.fetch_case({"patient_id": "XXXX XXXX 9999"}, 48, self.client(), d, datetime(2026, 12, 18, 2, tzinfo=timezone.utc))
            self.assertEqual(case["results"], {})
            out = vitals.add_patient_data(case, 120)
            self.assertIsNone(out["interview"])
            self.assertEqual(out["patient_id"], "XXXX XXXX 9999")

if __name__ == "__main__":
    unittest.main()

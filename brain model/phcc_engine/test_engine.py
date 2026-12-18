import json, unittest
from llm import summarise, facts_for
from engine import open_db, build_record, check_factor
from reports import render

def case(model="external_eye", scores=None, **kw):
    return {"patient_id": "T", "exam_date": "2026-01-01",
            "results": {model: {"scores": scores or {"cataract": 80, "normal": 10}}}, **kw}

class T(unittest.TestCase):
    def test_bad_score(self):
        with self.assertRaises(ValueError):
            build_record(case(scores={"cataract": 120}), open_db())
    def test_low_score_not_explained(self):
        f = build_record(case(scores={"cataract": 20}), open_db())["findings"][0]
        self.assertIsNone(f["explanation"])
    def test_missing_is_not_denied(self):
        self.assertEqual(check_factor(["smoking"], {}, [])["state"], "not recorded")
    def test_future_and_other_patient_excluded(self):
        db = open_db()
        db.execute("INSERT INTO records VALUES('T','diagnosis','diabetes',NULL,'2027-01-01',NULL,NULL)")
        db.execute("INSERT INTO records VALUES('X','diagnosis','diabetes',NULL,'2020-01-01',NULL,NULL)")
        self.assertEqual(build_record(case(), db)["history"], [])
    def test_tongue_never_explained(self):
        r = build_record(case("tongue", {"shenquao": 90}), open_db())
        self.assertIsNone(r["findings"][0]["explanation"])
    def test_patient_sees_no_scores(self):
        self.assertNotIn("score 80", render(build_record(case(), open_db()), "patient"))

class Matching(unittest.TestCase):
    def test_family_history_and_negation(self):
        for name in ("Family history of diabetes", "No diabetes", "Prediabetes"):
            h = [{"category": "diagnosis", "name": name, "recorded_on": None, "status": None, "source": None}]
            self.assertEqual(check_factor(["diabetes"], {}, h)["state"], "not recorded", name)

class Model(unittest.TestCase):
    def ask(self, text, ids=("F1",)):
        r = build_record(case(), open_db())
        reply = json.dumps({"sentences": [{"text": text, "facts": list(ids)}]})
        return summarise(r, "patient", send=lambda prompt: reply)

    def test_good_sentence_kept(self):
        self.assertIsNotNone(self.ask("The computer check suggests a possible cataract.")[0])
    def test_bad_sentences_dropped(self):
        for text in ("You have cataract.", "There is a 90 percent chance.", "This may be cancer."):
            self.assertIsNone(self.ask(text)[0], text)
        self.assertIsNone(self.ask("Please see a clinician.", ["F99"])[0])
    def test_model_offline(self):
        def offline(prompt):
            raise OSError
        self.assertIsNone(summarise(build_record(case(), open_db()), "doctor", send=offline)[0])
    def test_no_identifiers_sent(self):
        r = build_record(case(), open_db())
        r["patient_id"] = "SECRET-ID"
        self.assertNotIn("SECRET-ID", " ".join(facts_for(r, "doctor").values()))

if __name__ == "__main__":
    unittest.main()

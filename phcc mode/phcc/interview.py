"""Fast interactive bilingual (English + Tamil) patient voice intake, keyword router, and JSON persistence.

Uses the speech transcript variable `transcript_text` (`transcription.original_text` from voice_engine STT):
  1. Greets and asks what the patient needs with clear spoken/selectable choices.
  2. Matches spoken English/Tamil/Tanglish keywords (or spoken choice like "one", "two", or choice text).
  3. Asks at most 1 concise narrowing question (or General narrowing question if no keywords matched) with choices.
  4. Checks emergency warning signs throughout and escalates immediately if triggered.
  5. Saves the structured interview JSON and routes directly to the required examination(s).
"""
from datetime import datetime
import json
import pathlib
import re
import time
import uuid

from .config import CONFIG, Config


def b(en: str, ta: str) -> dict:
    return {"en": en, "ta": ta}


def pick_text(pair: dict, lang: str) -> str:
    return pair["ta"] if lang == "ta" else pair["en"]


EMERGENCY_ESCALATION_MESSAGE = b(
    "Your answer may indicate a problem that needs urgent medical attention. I am alerting the healthcare team now. Please stay here.",
    "உங்கள் பதில் உடனடி மருத்துவ கவனிப்பு தேவைப்படும் பிரச்சனையைக் குறிக்கலாம். நான் இப்போது மருத்துவக் குழுவிற்கு தகவல் தெரிவிக்கிறேன். தயவுசெய்து இங்கேயே இருங்கள்.",
)

OPENING_QUESTION = {
    "id": "main_complaint",
    "category": "opening",
    "text": b(
        "Hello! How can I help you today? Tell me what you feel, or choose one: Fever, Headache, Cough, Breathing trouble, Chest pain, Stomach pain, or Eye problem.",
        "வணக்கம்! இன்று உங்களுக்கு என்ன பிரச்சனை? பேசிச் சொல்லுங்கள், அல்லது ஒன்றைத் தேர்ந்தெடுக்கவும்: காய்ச்சல், தலைவலி, இருமல், மூச்சுத் திணறல், நெஞ்சு வலி, வயிற்று வலி, அல்லது கண் பிரச்சனை.",
    ),
    "choices": [
        {"id": "c_fever", "label": b("Fever or Cold", "காய்ச்சல் / சளி"), "category": "fever", "exams": ["oral", "breathing"]},
        {"id": "c_head", "label": b("Headache or Dizziness", "தலைவலி / தலைச்சுற்றல்"), "category": "headache", "exams": ["eye", "breathing"]},
        {"id": "c_cough", "label": b("Cough or Sore Throat", "இருமல் / தொண்டை வலி"), "category": "cough_cold", "exams": ["oral", "breathing"]},
        {"id": "c_chest", "label": b("Breathing or Chest Pain", "மூச்சு / நெஞ்சு வலி"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
        {"id": "c_stomach", "label": b("Stomach or Vomiting", "வயிற்று வலி / வாந்தி"), "category": "abdominal", "exams": ["oral", "breathing"]},
        {"id": "c_eye", "label": b("Eye Problem", "கண் பிரச்சனை"), "category": "eye", "exams": ["eye"]},
        {"id": "c_other", "label": b("Something Else", "வேறு பிரச்சனை"), "category": "general", "exams": ["breathing", "oral", "eye", "ecg"]},
    ],
}

EMERGENCY_KEYWORDS = (
    "severe difficulty breathing", "trouble breathing", "can't breathe", "cannot breathe", "unable to breathe",
    "gasping", "severe chest pain", "crushing chest", "chest pressure", "fainting", "fainted", "unconscious",
    "seizure", "seizures", "fits", "convulsion", "heavy bleeding", "vomiting blood", "coughing blood",
    "blood in vomit", "black stool", "facial droop", "one sided weakness", "sudden loss of vision",
    "severe allergic", "tongue swelling", "throat swelling", "self harm", "suicide", "kill myself",
    "overdose", "poisoning", "rigid abdomen",
    "கடுமையான மூச்சுத் திணறல்", "மூச்சு விட முடியவில்லை", "கடுமையான நெஞ்சு வலி",
    "நினைவிழப்பு", "வலிப்பு", "அதிக ரத்தப்போக்கு", "ரத்த வாந்தி", "இருமலில் ரத்தம்",
    "திடீர் பார்வை இழப்பு", "தற்கொலை", "விஷம்",
    "moochu vida mudiyala", "kadumaiyana nenju vali", "valippu", "raththa vaanthi",
)

SYMPTOM_MODULES = [
    {
        "id": "fever",
        "title": b("Fever / Infection", "காய்ச்சல் / தொற்று"),
        "triage_id": "fever",
        "exams": ["oral", "breathing"],
        "keywords": (
            "fever", "high temperature", "temperature", "chills", "shivering", "sweating", "febrile", "flu",
            "காய்ச்சல்", "காய்சல்", "சுரம்", "குளிர்", "நடுக்கம்",
            "kaichal", "kaaychal", "juram", "kulir",
        ),
        "narrow": {
            "id": "narrow_fever",
            "text": b(
                "Got it. Do you also have a cough or breathing trouble, or just fever and sore throat?",
                "புரிந்தது. காய்ச்சலுடன் இருமல் அல்லது மூச்சுச் சிரமம் உள்ளதா, அல்லது காய்ச்சலும் தொண்டை வலியும் மட்டுமா?",
            ),
            "choices": [
                {"id": "f1", "label": b("Fever or sore throat", "காய்ச்சல் / தொண்டை வலி"), "category": "fever", "exams": ["oral", "breathing"]},
                {"id": "f2", "label": b("With cough or breathing trouble", "இருமல் / மூச்சுச் சிரமத்துடன்"), "category": "breathing", "exams": ["breathing", "oral"]},
                {"id": "f3", "label": b("Just mouth and tongue check", "வாய் மற்றும் நாக்கு பரிசோதனை மட்டும்"), "category": "fever", "exams": ["oral"]},
            ],
        },
    },
    {
        "id": "headache",
        "title": b("Headache / Dizziness", "தலைவலி / தலைச்சுற்றல்"),
        "triage_id": "headache",
        "exams": ["eye", "breathing"],
        "keywords": (
            "headache", "head ache", "head pain", "migraine", "dizzy", "dizziness", "giddiness", "vertigo", "spinning",
            "தலைவலி", "தலை வலி", "தலவலி", "தலைச்சுற்றல்", "தலைசுற்றல்", "மயக்கம்",
            "thalaivali", "thalai vali", "thalaisutral",
        ),
        "narrow": {
            "id": "narrow_head",
            "text": b(
                "Do you have blurry vision or eye strain with the headache, or dizziness?",
                "தலைவலியுடன் மங்கலான பார்வை அல்லது கண் சோர்வு உள்ளதா, அல்லது தலைச்சுற்றலா?",
            ),
            "choices": [
                {"id": "h1", "label": b("Headache with blurry vision", "தலைவலி / மங்கலான பார்வை"), "category": "headache", "exams": ["eye", "breathing"]},
                {"id": "h2", "label": b("Dizziness or lightheaded", "தலைச்சுற்றல் / மயக்கம்"), "category": "headache", "exams": ["breathing", "eye"]},
                {"id": "h3", "label": b("Eye check only", "கண் பரிசோதனை மட்டும்"), "category": "eye", "exams": ["eye"]},
            ],
        },
    },
    {
        "id": "cough_cold",
        "title": b("Cough / Cold / Throat", "இருமல் / சளி / தொண்டை"),
        "triage_id": "sore_throat",
        "exams": ["oral", "breathing"],
        "keywords": (
            "cough", "cold", "sore throat", "throat pain", "mucus", "phlegm", "runny nose", "blocked nose", "sneezing", "swallowing",
            "இருமல்", "சளி", "தொண்டை வலி", "தொண்டை", "மூக்கு ஒழுகுதல்", "மூக்கடைப்பு",
            "irumal", "sali", "thondai vali", "thondai",
        ),
        "narrow": {
            "id": "narrow_cough",
            "text": b(
                "Is it mainly a sore throat, or do you also feel breathless or wheezy?",
                "தொண்டை வலி மட்டுமா, அல்லது மூச்சு விடுவதில் சிரமமும் உள்ளதா?",
            ),
            "choices": [
                {"id": "cc1", "label": b("Mainly sore throat or cold", "தொண்டை வலி / சளி மட்டும்"), "category": "cough_cold", "exams": ["oral", "breathing"]},
                {"id": "cc2", "label": b("Cough with breathing trouble", "இருமல் மற்றும் மூச்சுச் சிரமம்"), "category": "breathing", "exams": ["breathing", "oral"]},
                {"id": "cc3", "label": b("Mouth and throat photo only", "வாய் / தொண்டை படம் மட்டும்"), "category": "cough_cold", "exams": ["oral"]},
            ],
        },
    },
    {
        "id": "breathing",
        "title": b("Breathing Difficulty", "மூச்சு விடுவதில் சிரமம்"),
        "triage_id": "breathing_issue",
        "exams": ["breathing", "ecg"],
        "keywords": (
            "breathing", "breathless", "shortness of breath", "wheezing", "asthma", "suffocating", "tight chest",
            "மூச்சு", "மூச்சுத்திணறல்", "மூச்சு திணறல்", "மூச்சுதிணறல்", "இளைப்பு", "ஆஸ்துமா",
            "moochu", "ilaippu",
        ),
        "narrow": {
            "id": "narrow_breath",
            "text": b(
                "Is this a mild checkup, or are you struggling hard to breathe right now?",
                "இது சாதாரண பரிசோதனையா, அல்லது இப்போது மூச்சு விட மிகவும் சிரமப்படுகிறீர்களா?",
            ),
            "choices": [
                {"id": "b1", "label": b("Mild, start breathing check", "லேசானது, மூச்சுப் பரிசோதனை தொடங்கவும்"), "category": "breathing", "exams": ["breathing", "ecg"]},
                {"id": "b2", "label": b("With chest discomfort (ECG first)", "நெஞ்சு அசௌகரியத்துடன் (முதலில் இ.சி.ஜி)"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
                {"id": "b3", "label": b("Struggling hard right now", "இப்போது மிகவும் சிரமமாக உள்ளது"), "emergency": True},
            ],
        },
    },
    {
        "id": "chest_heart",
        "title": b("Chest Pain / Heart", "நெஞ்சு வலி / இதயம்"),
        "triage_id": "chest_heart",
        "exams": ["ecg", "breathing"],
        "keywords": (
            "chest pain", "chest discomfort", "chest tightness", "heart", "palpitation", "palpitations", "racing heart", "heartbeat",
            "நெஞ்சு வலி", "நெஞ்சுவலி", "மார்பு வலி", "இதயம்", "படபடப்பு", "நெஞ்சு",
            "nenju vali", "nenju", "padapadappu", "idhayam",
        ),
        "narrow": {
            "id": "narrow_chest",
            "text": b(
                "Is it severe crushing chest pain right now, or a routine heart and ECG check?",
                "இப்போது கடுமையான நெஞ்சு வலி உள்ளதா, அல்லது வழக்கமான இதய இ.சி.ஜி பரிசோதனையா?",
            ),
            "choices": [
                {"id": "ch1", "label": b("Routine ECG and breathing check", "வழக்கமான இ.சி.ஜி மற்றும் மூச்சுப் பரிசோதனை"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
                {"id": "ch2", "label": b("ECG check only", "இ.சி.ஜி பரிசோதனை மட்டும்"), "category": "chest_heart", "exams": ["ecg"]},
                {"id": "ch3", "label": b("Severe chest pain right now", "இப்போது கடுமையான நெஞ்சு வலி உள்ளது"), "emergency": True},
            ],
        },
    },
    {
        "id": "abdominal",
        "title": b("Stomach / Vomiting", "வயிற்று வலி / வாந்தி"),
        "triage_id": "fever",
        "exams": ["oral", "breathing"],
        "keywords": (
            "stomach", "abdomen", "abdominal", "belly", "tummy", "vomit", "vomiting", "nausea",
            "diarrhoea", "diarrhea", "loose stool", "loose motion", "constipation", "acidity", "gastric",
            "வயிறு", "வயிற்று வலி", "வயிற்றுவலி", "வயித்து வலி", "வாந்தி", "குமட்டல்", "வயிற்றுப்போக்கு", "வயித்துப்போக்கு",
            "vayiru", "vayitru vali", "vaanthi",
        ),
        "narrow": {
            "id": "narrow_abd",
            "text": b(
                "Do you also have fever or dry mouth, or stomach discomfort only?",
                "இதனுடன் காய்ச்சல் அல்லது வாய் வறட்சி உள்ளதா, அல்லது வயிற்று வலி மட்டுமா?",
            ),
            "choices": [
                {"id": "a1", "label": b("With fever or dry tongue", "காய்ச்சல் / நாக்கு பரிசோதனை"), "category": "abdominal", "exams": ["oral", "breathing"]},
                {"id": "a2", "label": b("Breathing and general check", "மூச்சு மற்றும் பொதுப் பரிசோதனை"), "category": "abdominal", "exams": ["breathing", "oral"]},
            ],
        },
    },
    {
        "id": "eye",
        "title": b("Eye Symptoms", "கண் பிரச்சனை"),
        "triage_id": "eye_check",
        "exams": ["eye"],
        "keywords": (
            "eye", "eyes", "vision", "blurred", "blurry", "red eye", "watering", "itchy eye",
            "கண்", "கண் வலி", "கண் சிவப்பு", "பார்வை", "மங்கலான பார்வை",
            "kan", "kan vali", "paarvai",
        ),
        "narrow": {
            "id": "narrow_eye",
            "text": b(
                "Do you only need the eye examination, or do you also have a headache?",
                "கண் பரிசோதனை மட்டும் போதுமா, அல்லது தலைவலியும் உள்ளதா?",
            ),
            "choices": [
                {"id": "e1", "label": b("Eye examination only", "கண் பரிசோதனை மட்டும்"), "category": "eye", "exams": ["eye"]},
                {"id": "e2", "label": b("Eye check with headache", "தலைவலியுடன் கண் பரிசோதனை"), "category": "headache", "exams": ["eye", "breathing"]},
            ],
        },
    },
    {
        "id": "urinary",
        "title": b("Urinary Symptoms", "சிறுநீர் அறிகுறிகள்"),
        "triage_id": "all",
        "exams": ["breathing"],
        "keywords": ("urine", "urinary", "urinate", "peeing", "bladder", "சிறுநீர்", "siruneer"),
        "narrow": {
            "id": "narrow_uri",
            "text": b("Do you also have fever, or would you like a general checkup?", "காய்ச்சலும் உள்ளதா, அல்லது பொதுப் பரிசோதனையா?"),
            "choices": [
                {"id": "u1", "label": b("With fever (Mouth & Breathing)", "காய்ச்சலுடன்"), "category": "fever", "exams": ["oral", "breathing"]},
                {"id": "u2", "label": b("General breathing check", "மூச்சுப் பரிசோதனை"), "category": "urinary", "exams": ["breathing"]},
            ],
        },
    },
    {
        "id": "skin_wound",
        "title": b("Skin / Wound / Burn", "தோல் / காயம் / தீக்காயம்"),
        "triage_id": "all",
        "exams": ["oral"],
        "keywords": ("skin", "rash", "itch", "wound", "cut", "injury", "burn", "தோல்", "அரிப்பு", "தடிப்பு", "காயம்", "தீக்காயம்"),
        "narrow": {
            "id": "narrow_skin",
            "text": b("Do you also have fever or breathing difficulty?", "இதனுடன் காய்ச்சல் அல்லது மூச்சுச் சிரமம் உள்ளதா?"),
            "choices": [
                {"id": "s1", "label": b("With fever", "காய்ச்சலுடன்"), "category": "fever", "exams": ["oral", "breathing"]},
                {"id": "s2", "label": b("General checkup", "பொதுப் பரிசோதனை"), "category": "skin_wound", "exams": ["breathing", "oral"]},
            ],
        },
    },
    {
        "id": "joint_back",
        "title": b("Joint / Back / Body Pain", "மூட்டு / முதுகு / உடல் வலி"),
        "triage_id": "all",
        "exams": ["breathing"],
        "keywords": ("joint", "knee", "back pain", "neck pain", "body pain", "muscle", "மூட்டு வலி", "முதுகு வலி", "உடல் வலி"),
        "narrow": {
            "id": "narrow_joint",
            "text": b("Do you also have fever or chest discomfort?", "இதனுடன் காய்ச்சல் அல்லது நெஞ்சு அசௌகரியம் உள்ளதா?"),
            "choices": [
                {"id": "j1", "label": b("Body pain with fever", "காய்ச்சலுடன் உடல் வலி"), "category": "fever", "exams": ["oral", "breathing"]},
                {"id": "j2", "label": b("Breathing check only", "மூச்சுப் பரிசோதனை மட்டும்"), "category": "joint_back", "exams": ["breathing"]},
            ],
        },
    },
]

GENERAL_NARROW_QUESTION = {
    "id": "general_narrow",
    "category": "general",
    "text": b(
        "I want to start the right check for you. Which area is troubling you most?",
        "உங்களுக்கு சரியான பரிசோதனையைத் தொடங்க வேண்டும். எந்தப் பகுதியில் அதிக சிரமம் உள்ளது?",
    ),
    "choices": [
        {"id": "g1", "label": b("Fever, mouth or throat", "காய்ச்சல், வாய் அல்லது தொண்டை"), "category": "fever", "exams": ["oral", "breathing"]},
        {"id": "g2", "label": b("Headache or eyes", "தலைவலி அல்லது கண்"), "category": "eye", "exams": ["eye", "breathing"]},
        {"id": "g3", "label": b("Chest or heart (ECG)", "நெஞ்சு அல்லது இதயம் (இ.சி.ஜி)"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
        {"id": "g4", "label": b("Breathing trouble", "மூச்சுத் திணறல்"), "category": "breathing", "exams": ["breathing", "ecg"]},
        {"id": "g5", "label": b("Full general checkup", "முழு பொதுப் பரிசோதனை"), "category": "general", "exams": ["breathing", "oral", "eye", "ecg"]},
    ],
}

GENERAL_MODULE = {
    "id": "general",
    "title": b("General Checkup", "பொதுப் பரிசோதனை"),
    "triage_id": "all",
    "exams": ["breathing", "oral", "eye", "ecg"],
    "questions": [GENERAL_NARROW_QUESTION],
}

MODULES_BY_ID = {m["id"]: m for m in SYMPTOM_MODULES}


def extract_stt_text(stt_result: dict) -> str:
    """Pull the transcribed speech string out of the voice_engine STT JSON payload."""
    if not isinstance(stt_result, dict):
        return ""
    tr = stt_result.get("transcription") or {}
    return (tr.get("original_text") or "").strip()


def _match_phrases(text: str, phrases: tuple[str, ...]) -> list[str]:
    low = " " + re.sub(r"[^\w\s\u0b80-\u0bff]+", " ", (text or "").lower()) + " "
    hits = []
    for kw in phrases:
        kw_low = kw.lower().strip()
        if not kw_low:
            continue
        if re.search(r"[\u0b80-\u0bff]", kw_low) or " " in kw_low:
            if kw_low in low:
                hits.append(kw)
        elif f" {kw_low} " in low:
            hits.append(kw)
    return hits


def detect_emergency(text: str) -> list[str]:
    return _match_phrases(text, EMERGENCY_KEYWORDS)


def detect_symptoms(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Return (ordered_module_ids, {module_id: [matched_keywords]}) from patient speech."""
    matched_ids = []
    hits_by_mod = {}
    for mod in SYMPTOM_MODULES:
        hits = _match_phrases(text, mod["keywords"])
        if hits:
            matched_ids.append(mod["id"])
            hits_by_mod[mod["id"]] = hits
    return matched_ids, hits_by_mod


def _detect_script_lang(text: str, requested_lang: str) -> str:
    if requested_lang in ("en", "ta"):
        return requested_lang
    if re.search(r"[\u0b80-\u0bff]", text or ""):
        return "ta"
    return "en"


def _match_choice(text: str, choices: list[dict], choice_id: str | None = None) -> dict | None:
    if choice_id:
        for ch in choices:
            if ch["id"] == choice_id:
                return ch
    norm = re.sub(r"[^\w\s\u0b80-\u0bff]+", " ", (text or "").lower()).strip()
    if not norm:
        return None
    # Match ordinal / spoken number ("1", "one", "option 2", "first", "second", "ஒன்று", "இரண்டு")
    num_words = {
        "1": 0, "one": 0, "first": 0, "option 1": 0, "option one": 0, "ஒன்று": 0,
        "2": 1, "two": 1, "second": 1, "option 2": 1, "option two": 1, "இரண்டு": 1,
        "3": 2, "three": 2, "third": 2, "option 3": 2, "option three": 2, "மூன்று": 2,
        "4": 3, "four": 3, "fourth": 3, "option 4": 3, "option four": 3, "நான்கு": 3,
        "5": 4, "five": 4, "fifth": 4, "option 5": 4, "option five": 4, "ஐந்து": 4,
    }
    for k, idx in num_words.items():
        if norm == k or f" {k} " in f" {norm} ":
            if 0 <= idx < len(choices):
                return choices[idx]
    # Match best overlapping words against choice labels (EN + TA)
    words = {w for w in norm.split() if len(w) >= 3}
    best, best_score = None, 0
    for ch in choices:
        lbl = f"{ch['label']['en']} {ch['label']['ta']}".lower()
        lbl_words = set(re.sub(r"[^\w\s\u0b80-\u0bff]+", " ", lbl).split())
        score = len(words & lbl_words)
        if ch["label"]["en"].lower() in norm or ch["label"]["ta"].lower() in norm:
            score += 3
        if score > best_score:
            best, best_score = ch, score
    return best if best_score > 0 else None


class InterviewSession:
    """Fast 2-step conversational voice intake: greet -> narrow with choices -> start required exam."""

    def __init__(self, cfg: Config = CONFIG, language: str = "auto", patient_id: str | None = None):
        self.cfg = cfg
        self.interview_id = uuid.uuid4().hex[:12]
        self.requested_language = language if language in ("en", "ta", "auto") else "auto"
        self.active_language = "ta" if language == "ta" else "en"
        self.patient_id = (patient_id or "").strip()[:64] or None
        self.started_at = time.time()
        self.updated_at = self.started_at
        self.status = "awaiting_complaint"  # awaiting_complaint | narrowing | ready | emergency
        self.matched_categories: list[str] = []
        self.matched_keywords: dict[str, list[str]] = {}
        self.chosen_exams: list[str] | None = None
        self.fallback_used = False
        self.emergency_escalated = False
        self.warning_signs: list[str] = []
        self.current_question: dict | None = dict(OPENING_QUESTION)
        self.qa: list[dict] = []
        self.last_transcript_text = ""

    def _record_keywords(self, text: str):
        new_mods, new_hits = detect_symptoms(text)
        for mid in new_mods:
            if mid not in self.matched_categories:
                self.matched_categories.append(mid)
            existing = self.matched_keywords.setdefault(mid, [])
            for kw in new_hits[mid]:
                if kw not in existing:
                    existing.append(kw)

    def submit_answer(self, transcript_text: str, stt_result: dict | None = None,
                      source: str = "speech", choice_id: str | None = None, on_emergency=None) -> dict:
        transcript_text = (transcript_text or "").strip()
        self.last_transcript_text = transcript_text
        self.updated_at = time.time()

        detected_lang = (stt_result or {}).get("detected_language")
        if self.requested_language == "auto" and detected_lang in ("en", "ta"):
            self.active_language = detected_lang
        elif self.requested_language == "auto" and transcript_text:
            self.active_language = _detect_script_lang(transcript_text, "auto")

        cur = self.current_question or OPENING_QUESTION
        cur_id = cur["id"]
        cur_choices = cur.get("choices", [])
        picked = _match_choice(transcript_text, cur_choices, choice_id=choice_id)
        spoken_or_label = transcript_text or (pick_text(picked["label"], self.active_language) if picked else "")

        self.qa.append({
            "question_id": cur_id,
            "category": cur.get("category", "general"),
            "question_en": cur["text"]["en"],
            "question_ta": cur["text"]["ta"],
            "question_shown": pick_text(cur["text"], self.active_language),
            "transcript_text": spoken_or_label,
            "choice_id": picked["id"] if picked else None,
            "source": source,
            "detected_language": detected_lang,
            "language_confidence": (stt_result or {}).get("language_confidence"),
            "answered_at": _iso(self.updated_at),
        })

        # 1. Safety first
        emerg_hits = detect_emergency(spoken_or_label)
        if picked and picked.get("emergency"):
            emerg_hits = emerg_hits or ["patient_selected_severe_symptom"]
        if emerg_hits:
            self.emergency_escalated = True
            for h in emerg_hits:
                if h not in self.warning_signs:
                    self.warning_signs.append(h)
            self.status = "emergency"
            self.current_question = None
            if on_emergency is not None:
                on_emergency(self.to_dict())
            self.save()
            return self.snapshot()

        # 2. Extract keywords from speech or tapped choice
        self._record_keywords(spoken_or_label)
        if picked and picked.get("category") and picked["category"] != "general":
            cat = picked["category"]
            if cat not in self.matched_categories:
                self.matched_categories.append(cat)
            self.matched_keywords.setdefault(cat, [])
            if pick_text(picked["label"], self.active_language) not in self.matched_keywords[cat]:
                self.matched_keywords[cat].append(pick_text(picked["label"], self.active_language))

        # 3. Turn 1 -> ask 1 short narrowing question with choices
        if cur_id == OPENING_QUESTION["id"]:
            if self.matched_categories:
                self.fallback_used = False
                primary = MODULES_BY_ID[self.matched_categories[0]]
                self.current_question = {**primary["narrow"], "category": primary["id"]}
            else:
                self.fallback_used = True
                self.current_question = dict(GENERAL_NARROW_QUESTION)
            self.status = "narrowing"
            self.save()
            return self.snapshot()

        # 4. Turn 2 -> finalize narrowed exams & ready to start immediately
        if picked and picked.get("exams"):
            self.chosen_exams = list(picked["exams"])
        if self.matched_categories:
            self.fallback_used = False
        self.current_question = None
        self.status = "ready"
        self.save()
        return self.snapshot()

    def skip_question(self) -> dict:
        self.updated_at = time.time()
        self.current_question = None
        self.status = "ready"
        self.save()
        return self.snapshot()

    def finish(self) -> dict:
        self.updated_at = time.time()
        if self.status != "emergency":
            self.status = "ready"
        self.current_question = None
        self.save()
        return self.snapshot()

    def recommended_exams(self) -> list[str]:
        if self.chosen_exams:
            return list(self.chosen_exams)
        if not self.matched_categories:
            return list(GENERAL_MODULE["exams"])
        out: list[str] = []
        for mid in self.matched_categories:
            for eid in MODULES_BY_ID[mid]["exams"]:
                if eid not in out:
                    out.append(eid)
        return out or list(GENERAL_MODULE["exams"])

    def primary_triage_id(self) -> str:
        if self.matched_categories:
            return MODULES_BY_ID[self.matched_categories[0]]["triage_id"]
        return "all"

    def to_dict(self) -> dict:
        lang = self.active_language
        complaints = []
        for mid in self.matched_categories:
            mod = MODULES_BY_ID[mid]
            complaints.append({
                "category": mid,
                "title": mod["title"]["en"],
                "title_ta": mod["title"]["ta"],
                "matched_keywords": self.matched_keywords.get(mid, []),
            })
        return {
            "schema_version": "1.0",
            "visit_id": self.interview_id,
            "interview_id": self.interview_id,
            "patient_id": self.patient_id,
            "language": lang,
            "requested_language": self.requested_language,
            "status": self.status,
            "started_at": _iso(self.started_at),
            "updated_at": _iso(self.updated_at),
            "last_transcript_text": self.last_transcript_text,
            "matched_categories": list(self.matched_categories),
            "matched_keywords": dict(self.matched_keywords),
            "fallback_general_questions": self.fallback_used,
            "main_complaints": complaints,
            "recommended_exams": self.recommended_exams(),
            "triage_reason": self.primary_triage_id(),
            "safety": {
                "emergency_checked": True,
                "emergency_escalated": self.emergency_escalated,
                "warning_signs_reported": list(self.warning_signs),
                "staff_alerted": self.emergency_escalated,
            },
            "qa": list(self.qa),
            "handover": {
                "summary": self._handover_summary(),
                "clinician_review_status": "pending",
            },
            "notes": [
                "Preliminary intake only: not a diagnosis, prescription, or emergency clearance.",
                "Original spoken transcripts are preserved alongside matched categories.",
            ],
        }

    def _handover_summary(self) -> str:
        answered = [x for x in self.qa if x.get("transcript_text")]
        if not answered:
            return "No spoken answers recorded yet."
        cats = ", ".join(self.matched_categories) if self.matched_categories else "general"
        lines = [f"Patient reports ({cats}): {answered[0]['transcript_text']}"]
        for item in answered[1:]:
            lines.append(f"- {item['question_en']} -> {item['transcript_text']}")
        if self.emergency_escalated:
            lines.append(f"URGENT WARNING SIGNS: {', '.join(self.warning_signs)}")
        return "\n".join(lines)

    def snapshot(self) -> dict:
        lang = self.active_language
        q_payload = None
        if self.current_question:
            q = self.current_question
            q_payload = {
                "id": q["id"],
                "category": q.get("category"),
                "text": pick_text(q["text"], lang),
                "text_en": q["text"]["en"],
                "text_ta": q["text"]["ta"],
                "choices": [
                    {
                        "id": c["id"],
                        "label": pick_text(c["label"], lang),
                        "label_en": c["label"]["en"],
                        "label_ta": c["label"]["ta"],
                    }
                    for c in q.get("choices", [])
                ],
            }
        elif self.status == "emergency":
            q_payload = {
                "id": "emergency_escalation",
                "category": "safety",
                "text": pick_text(EMERGENCY_ESCALATION_MESSAGE, lang),
                "text_en": EMERGENCY_ESCALATION_MESSAGE["en"],
                "text_ta": EMERGENCY_ESCALATION_MESSAGE["ta"],
                "choices": [],
            }

        return {
            "interview_id": self.interview_id,
            "status": self.status,
            "language": lang,
            "requested_language": self.requested_language,
            "patient_id": self.patient_id,
            "last_transcript_text": self.last_transcript_text,
            "matched_categories": [
                {"id": m, "title": pick_text(MODULES_BY_ID[m]["title"], lang),
                 "title_en": MODULES_BY_ID[m]["title"]["en"], "title_ta": MODULES_BY_ID[m]["title"]["ta"],
                 "keywords": self.matched_keywords.get(m, [])}
                for m in self.matched_categories
            ],
            "fallback_general_questions": self.fallback_used,
            "recommended_exams": self.recommended_exams(),
            "triage_reason": self.primary_triage_id(),
            "emergency_escalated": self.emergency_escalated,
            "warning_signs": list(self.warning_signs),
            "current_question": q_payload,
            "qa": list(self.qa),
            "saved_file": f"data/interviews/{self.interview_id}.json",
        }

    def save(self) -> pathlib.Path:
        idir = self.cfg.interview_dir
        idir.mkdir(parents=True, exist_ok=True)
        out_path = idir / f"{self.interview_id}.json"
        payload = self.to_dict()
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        idx_path = idir / "index.jsonl"
        rows = []
        if idx_path.exists():
            for line in idx_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if row.get("interview_id") != self.interview_id:
                        rows.append(row)
                except ValueError:
                    pass
        rows.append({
            "interview_id": self.interview_id,
            "patient_id": self.patient_id,
            "status": self.status,
            "language": self.active_language,
            "matched_categories": self.matched_categories,
            "emergency_escalated": self.emergency_escalated,
            "updated_at": payload["updated_at"],
            "file": f"{self.interview_id}.json",
        })
        idx_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        return out_path


def load_interview(cfg: Config, interview_id: str) -> dict | None:
    if not interview_id:
        return None
    p = cfg.interview_dir / f"{interview_id}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _iso(ts: float | None) -> str | None:
    return None if ts is None else datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")

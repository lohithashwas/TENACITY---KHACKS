"""Fast interactive bilingual (English + Tamil) patient voice intake, keyword router, and JSON persistence.

Clinical intake standard:
  1. Opening question: greet the patient and ask what brought them in (with spoken/selectable symptom choices).
  2. Ask 2-3 concise, clinically standard, symptom-specific questions (onset/duration, key associated/severity
     check, and context) — each with clear choices INCLUDING a "None / No other symptoms" option so the patient
     is never forced into irrelevant options.
  3. Check emergency warning signs throughout and escalate immediately if triggered.
  4. Route directly to the required examination(s), including wound, burn, and allergy (skin).
"""
from datetime import datetime
import json
import pathlib
import re
import time
import uuid

from . import supabase_conv
from .config import CONFIG, Config


def b(en: str, ta: str) -> dict:
    return {"en": en, "ta": ta}


def pick_text(pair: dict, lang: str) -> str:
    return pair["ta"] if lang == "ta" else pair["en"]


def _none_choice(en: str = "None / No other symptoms", ta: str = "இல்லை / வேறு அறிகுறி இல்லை") -> dict:
    return {"id": "none", "label": b(en, ta), "is_none": True}


EMERGENCY_ESCALATION_MESSAGE = b(
    "Your answer may indicate a problem that needs urgent medical attention. I am alerting the healthcare team now. Please stay here.",
    "உங்கள் பதில் உடனடி மருத்துவ கவனிப்பு தேவைப்படும் பிரச்சனையைக் குறிக்கலாம். நான் இப்போது மருத்துவக் குழுவிற்கு தகவல் தெரிவிக்கிறேன். தயவுசெய்து இங்கேயே இருங்கள்.",
)

OPENING_QUESTION = {
    "id": "main_complaint",
    "category": "opening",
    "text": b(
        "Hello! What health problem brings you here today? Speak clearly or choose one below.",
        "வணக்கம்! இன்று உங்களுக்கு என்ன உடல்நலப் பிரச்சனை உள்ளது? பேசிச் சொல்லுங்கள் அல்லது கீழே ஒன்றைத் தேர்ந்தெடுக்கவும்.",
    ),
    "choices": [
        {"id": "c_fever", "label": b("Fever or Cold", "காய்ச்சல் / சளி"), "category": "fever", "exams": ["oral", "breathing"]},
        {"id": "c_head", "label": b("Headache or Dizziness", "தலைவலி / தலைச்சுற்றல்"), "category": "headache", "exams": ["eye", "breathing"]},
        {"id": "c_cough", "label": b("Cough or Sore Throat", "இருமல் / தொண்டை வலி"), "category": "cough_cold", "exams": ["oral", "breathing"]},
        {"id": "c_chest", "label": b("Breathing or Chest Pain", "மூச்சு / நெஞ்சு வலி"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
        {"id": "c_eye", "label": b("Eye Problem", "கண் பிரச்சனை"), "category": "eye", "exams": ["eye"]},
        {"id": "c_wound", "label": b("Wound or Injury", "காயம் / வெட்டு"), "category": "wound", "exams": ["wound"]},
        {"id": "c_burn", "label": b("Burn", "தீக்காயம்"), "category": "burn", "exams": ["burn"]},
        {"id": "c_allergy", "label": b("Allergy or Skin Rash", "அலர்ஜி / தோல் தடிப்பு"), "category": "allergy", "exams": ["allergy"]},
        {"id": "c_limb", "label": b("Knee, Leg, Hand or Joint Pain", "முழங்கால், கால், கை அல்லது மூட்டு வலி"), "category": "limb_pain", "exams": ["pain_area"]},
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

NONE_WORDS = {
    "none", "no", "nope", "nothing", "nothing else", "no other", "no other symptoms",
    "nil", "na", "no thanks", "not really",
    "இல்லை", "வேற இல்லை", "வேறு இல்லை", "வேறு அறிகுறி இல்லை", "எதுவுமில்லை", "illa", "illai",
}


# ---- Standard 2-3 clinical follow-up questions per symptom (Sahaaya Vision AI standard) -------------
SYMPTOM_MODULES = [
    {
        "id": "fever",
        "title": b("Fever / Infection", "காய்ச்சல் / தொற்று"),
        "triage_id": "fever",
        "exams": ["oral", "breathing"],
        "keywords": (
            "fever", "high temperature", "temperature", "chills", "shivering", "sweating", "febrile", "flu",
            "காய்ச்சல்", "காய்சல்", "சுரம்", "குளிர்", "நடுக்கம்", "kaichal", "kaaychal", "juram",
        ),
        "questions": [
            {
                "id": "fever_duration",
                "text": b("How many days have you had the fever, and is it mild or high?", "காய்ச்சல் எத்தனை நாட்களாக உள்ளது, லேசானதா அல்லது அதிகமாக உள்ளதா?"),
                "choices": [
                    {"id": "fd1", "label": b("Started today / yesterday", "இன்று / நேற்று தொடங்கியது")},
                    {"id": "fd2", "label": b("Two to three days", "இரண்டு அல்லது மூன்று நாட்கள்")},
                    {"id": "fd3", "label": b("More than three days", "மூன்று நாட்களுக்கு மேல்")},
                    _none_choice("Not sure", "தெரியவில்லை"),
                ],
            },
            {
                "id": "fever_associated",
                "text": b("Along with fever, do you have cough, sore throat, body pain, or vomiting?", "காய்ச்சலுடன் இருமல், தொண்டை வலி, உடல் வலி, அல்லது வாந்தி உள்ளதா?"),
                "choices": [
                    {"id": "fa1", "label": b("Cough or sore throat", "இருமல் / தொண்டை வலி"), "exams": ["oral", "breathing"]},
                    {"id": "fa2", "label": b("Chills, shivering or body pain", "குளிர், நடுக்கம் அல்லது உடல் வலி")},
                    {"id": "fa3", "label": b("Vomiting or loose stools", "வாந்தி அல்லது வயிற்றுப்போக்கு")},
                    _none_choice("None / Fever only", "இல்லை / காய்ச்சல் மட்டும்"),
                ],
            },
            {
                "id": "fever_med",
                "text": b("Have you taken any fever medicine like paracetamol, or noticed confusion or breathing trouble?", "பாராசிட்டமால் போன்ற மருந்து எடுத்தீர்களா, அல்லது மூச்சுச் சிரமம் உள்ளதா?"),
                "choices": [
                    {"id": "fm1", "label": b("Took paracetamol / tablet", "மாத்திரை எடுத்தேன்")},
                    {"id": "fm2", "label": b("Breathing trouble with fever", "காய்ச்சலுடன் மூச்சுச் சிரமம்"), "exams": ["breathing", "oral"]},
                    _none_choice("None / No medicine taken", "இல்லை / மருந்து எடுக்கவில்லை"),
                ],
            },
        ],
    },
    {
        "id": "headache",
        "title": b("Headache / Dizziness", "தலைவலி / தலைச்சுற்றல்"),
        "triage_id": "headache",
        "exams": ["eye", "breathing"],
        "keywords": (
            "headache", "head ache", "head pain", "migraine", "dizzy", "dizziness", "giddiness", "vertigo", "spinning",
            "தலைவலி", "தலை வலி", "தலவலி", "தலைச்சுற்றல்", "தலைசுற்றல்", "மயக்கம்", "thalaivali", "thalai vali",
        ),
        "questions": [
            {
                "id": "head_onset",
                "text": b("When did the headache or dizziness start, and where is it felt?", "தலைவலி அல்லது தலைச்சுற்றல் எப்போது தொடங்கியது, எங்கே வலிக்கிறது?"),
                "choices": [
                    {"id": "ho1", "label": b("Forehead or both sides", "நெற்றி அல்லது இரு பக்கங்கள்")},
                    {"id": "ho2", "label": b("One side (throbbing)", "ஒரு பக்கம் (துடிக்கும் வலி)")},
                    {"id": "ho3", "label": b("Sudden severe headache", "திடீர் கடுமையான தலைவலி"), "emergency": True},
                    _none_choice("Dizziness only / Not sure", "தலைச்சுற்றல் மட்டும்"),
                ],
            },
            {
                "id": "head_vision",
                "text": b("Do you have blurred vision, light sensitivity, nausea, or fever with this?", "இதனுடன் மங்கலான பார்வை, வெளிச்சம் கூசுதல், குமட்டல், அல்லது காய்ச்சல் உள்ளதா?"),
                "choices": [
                    {"id": "hv1", "label": b("Blurred vision or eye strain", "மங்கலான பார்வை / கண் சோர்வு"), "exams": ["eye", "breathing"]},
                    {"id": "hv2", "label": b("Nausea or vomiting", "குமட்டல் அல்லது வாந்தி")},
                    {"id": "hv3", "label": b("Fever or stiff neck", "காய்ச்சல் அல்லது கழுத்து விறைப்பு"), "exams": ["oral", "eye"]},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "cough_cold",
        "title": b("Cough / Cold / Throat", "இருமல் / சளி / தொண்டை"),
        "triage_id": "sore_throat",
        "exams": ["oral", "breathing"],
        "keywords": (
            "cough", "cold", "sore throat", "throat pain", "mucus", "phlegm", "runny nose", "blocked nose", "sneezing", "swallowing",
            "இருமல்", "சளி", "தொண்டை வலி", "தொண்டை", "மூக்கடைப்பு", "irumal", "sali", "thondai vali",
        ),
        "questions": [
            {
                "id": "cough_type",
                "text": b("How long have you had the cough or cold, and is it dry or with mucus?", "இருமல் அல்லது சளி எத்தனை நாட்களாக உள்ளது, வறட்டு இருமலா அல்லது சளியுடன் உள்ளதா?"),
                "choices": [
                    {"id": "ct1", "label": b("Dry cough or sore throat", "வறட்டு இருமல் / தொண்டை வலி")},
                    {"id": "ct2", "label": b("Cough with mucus/phlegm", "சளியுடன் இருமல்")},
                    {"id": "ct3", "label": b("More than two weeks", "இரண்டு வாரங்களுக்கு மேல்")},
                    _none_choice("Runny nose only", "மூக்கு ஒழுகுதல் மட்டும்"),
                ],
            },
            {
                "id": "cough_assoc",
                "text": b("Do you also have fever, difficulty swallowing, or shortness of breath?", "இதனுடன் காய்ச்சல், விழுங்குவதில் சிரமம், அல்லது மூச்சுத் திணறல் உள்ளதா?"),
                "choices": [
                    {"id": "ca1", "label": b("Fever or throat pain", "காய்ச்சல் / தொண்டை வலி"), "exams": ["oral", "breathing"]},
                    {"id": "ca2", "label": b("Wheezing or breathless", "இளைப்பு / மூச்சுச் சிரமம்"), "exams": ["breathing", "oral"]},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "breathing",
        "title": b("Breathing Difficulty", "மூச்சு விடுவதில் சிரமம்"),
        "triage_id": "breathing_issue",
        "exams": ["breathing", "ecg"],
        "keywords": (
            "breathing", "breathless", "shortness of breath", "wheezing", "asthma", "suffocating", "tight chest",
            "மூச்சு", "மூச்சுத்திணறல்", "மூச்சு திணறல்", "மூச்சுதிணறல்", "இளைப்பு", "ஆஸ்துமா", "moochu", "ilaippu",
        ),
        "questions": [
            {
                "id": "breath_severity",
                "text": b("Did the breathing difficulty start suddenly, and can you speak a full sentence comfortably?", "மூச்சுச் சிரமம் திடீரென்று வந்ததா, சாதாரணமாக பேச முடிகிறதா?"),
                "choices": [
                    {"id": "bs1", "label": b("Mild, can speak normally", "லேசானது, சாதாரணமாக பேச முடிகிறது")},
                    {"id": "bs2", "label": b("Worse when lying down or walking", "படுக்கும்போது / நடக்கும்போது அதிகம்")},
                    {"id": "bs3", "label": b("Struggling hard to breathe now", "இப்போது மிகவும் சிரமமாக உள்ளது"), "emergency": True},
                    _none_choice(),
                ],
            },
            {
                "id": "breath_history",
                "text": b("Do you have wheezing, chest tightness, asthma, or a heart condition?", "உங்களுக்கு இளைப்பு சத்தம், நெஞ்சு இறுக்கம், ஆஸ்துமா, அல்லது இதயப் பிரச்சனை உள்ளதா?"),
                "choices": [
                    {"id": "bh1", "label": b("Asthma or wheezing", "ஆஸ்துமா / இளைப்பு"), "exams": ["breathing"]},
                    {"id": "bh2", "label": b("Chest tightness or heart history", "நெஞ்சு இறுக்கம் / இதயப் பிரச்சனை"), "exams": ["ecg", "breathing"]},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "chest_heart",
        "title": b("Chest Pain / Heart", "நெஞ்சு வலி / இதயம்"),
        "triage_id": "chest_heart",
        "exams": ["ecg", "breathing"],
        "keywords": (
            "chest pain", "chest discomfort", "chest tightness", "heart", "palpitation", "palpitations", "racing heart", "heartbeat",
            "நெஞ்சு வலி", "நெஞ்சுவலி", "மார்பு வலி", "இதயம்", "படபடப்பு", "நெஞ்சு", "nenju vali", "padapadappu",
        ),
        "questions": [
            {
                "id": "chest_feel",
                "text": b("Does it feel like mild tightness, a racing heartbeat, or severe crushing pressure?", "நெஞ்சில் லேசான இறுக்கம், இதய படபடப்பு, அல்லது கடுமையான அழுத்தம் போல் உள்ளதா?"),
                "choices": [
                    {"id": "cf1", "label": b("Mild discomfort or palpitations", "லேசான அசௌகரியம் / படபடப்பு"), "exams": ["ecg", "breathing"]},
                    {"id": "cf2", "label": b("Routine ECG checkup", "வழக்கமான இ.சி.ஜி பரிசோதனை"), "exams": ["ecg"]},
                    {"id": "cf3", "label": b("Severe pressure with sweating", "வியர்வையுடன் கடுமையான நெஞ்சு வலி"), "emergency": True},
                    _none_choice(),
                ],
            },
            {
                "id": "chest_spread",
                "text": b("Does the pain spread to your arm, neck, or back, or come with breathlessness or dizziness?", "வலி கை, கழுத்து, முதுகுக்கு பரவுகிறதா, அல்லது மூச்சுத் திணறல், தலைச்சுற்றல் உள்ளதா?"),
                "choices": [
                    {"id": "cs1", "label": b("Mild breathlessness", "லேசான மூச்சுத் திணறல்"), "exams": ["ecg", "breathing"]},
                    {"id": "cs2", "label": b("Diabetes or high BP history", "சர்க்கரை நோய் / ரத்த அழுத்தம் உள்ளது")},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "abdominal",
        "title": b("Stomach / Vomiting", "வயிற்று வலி / வாந்தி"),
        "triage_id": "fever",
        "exams": ["oral", "breathing"],
        "keywords": (
            "stomach", "abdomen", "abdominal", "belly", "tummy", "vomit", "vomiting", "nausea",
            "diarrhoea", "diarrhea", "loose stool", "loose motion", "constipation", "acidity", "gastric",
            "வயிறு", "வயிற்று வலி", "வயிற்றுவலி", "வயித்து வலி", "வாந்தி", "குமட்டல்", "வயிற்றுப்போக்கு", "vayiru", "vaanthi",
        ),
        "questions": [
            {
                "id": "abd_onset",
                "text": b("When did the stomach pain or vomiting start, and is it constant or comes and goes?", "வயிற்று வலி அல்லது வாந்தி எப்போது தொடங்கியது, தொடர்ந்து உள்ளதா அல்லது வந்து போகிறதா?"),
                "choices": [
                    {"id": "ao1", "label": b("Started today, comes and goes", "இன்று தொடங்கியது, விட்டு விட்டு வருகிறது")},
                    {"id": "ao2", "label": b("Since yesterday or longer", "நேற்று அல்லது அதற்கு மேல்")},
                    _none_choice("Mild acidity only", "லேசான நெஞ்செரிச்சல் மட்டும்"),
                ],
            },
            {
                "id": "abd_assoc",
                "text": b("Do you also have fever, loose stools, or difficulty keeping water down?", "இதனுடன் காய்ச்சல், வயிற்றுப்போக்கு, அல்லது தண்ணீர் குடிக்க முடியாத நிலை உள்ளதா?"),
                "choices": [
                    {"id": "aa1", "label": b("Fever or dry mouth", "காய்ச்சல் / வாய் வறட்சி"), "exams": ["oral", "breathing"]},
                    {"id": "aa2", "label": b("Loose stools", "வயிற்றுப்போக்கு")},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "eye",
        "title": b("Eye Symptoms", "கண் பிரச்சனை"),
        "triage_id": "eye_check",
        "exams": ["eye"],
        "keywords": (
            "eye", "eyes", "vision", "blurred", "blurry", "red eye", "watering", "itchy eye",
            "கண்", "கண் வலி", "கண் சிவப்பு", "பார்வை", "மங்கலான பார்வை", "kan", "kan vali", "paarvai",
        ),
        "questions": [
            {
                "id": "eye_which",
                "text": b("Which eye is affected, and do you have redness, pain, itching, or blurred vision?", "எந்தக் கண்ணில் பிரச்சனை உள்ளது, சிவப்பு, வலி, அரிப்பு, அல்லது மங்கலான பார்வை உள்ளதா?"),
                "choices": [
                    {"id": "ew1", "label": b("Redness, itching or watering", "சிவப்பு, அரிப்பு அல்லது நீர் வடிதல்"), "exams": ["eye"]},
                    {"id": "ew2", "label": b("Blurred vision or eye strain", "மங்கலான பார்வை / கண் சோர்வு"), "exams": ["eye"]},
                    {"id": "ew3", "label": b("Sudden loss of vision", "திடீர் பார்வை இழப்பு"), "emergency": True},
                    _none_choice("Routine eye check", "வழக்கமான கண் பரிசோதனை"),
                ],
            },
            {
                "id": "eye_context",
                "text": b("Was there any injury or dust splash, or do you also have a headache?", "கண்ணில் அடிபட்டதா அல்லது தூசி விழுந்ததா, அல்லது தலைவலியும் உள்ளதா?"),
                "choices": [
                    {"id": "ec1", "label": b("With headache", "தலைவலியுடன்"), "exams": ["eye", "breathing"]},
                    {"id": "ec2", "label": b("Wear glasses or contact lenses", "கண்ணாடி / லென்ஸ் அணிகிறேன்")},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "wound",
        "title": b("Wound / Cut / Injury", "காயம் / வெட்டு"),
        "triage_id": "wound_care",
        "exams": ["wound"],
        "keywords": (
            "wound", "cut", "injury", "injured", "scrape", "bleeding", "laceration", "bruise", "stitch",
            "காயம்", "வெட்டு", "அடி", "ரத்தம்", "kaayam", "vettu",
        ),
        "questions": [
            {
                "id": "wound_bleed",
                "text": b("When did the injury happen, and is it still actively bleeding heavily?", "காயம் எப்போது ஏற்பட்டது, இப்போது அதிக ரத்தப்போக்கு உள்ளதா?"),
                "choices": [
                    {"id": "wb1", "label": b("Minor cut or scrape, bleeding stopped", "சிறிய காயம், ரத்தப்போக்கு நின்றுவிட்டது"), "exams": ["wound"]},
                    {"id": "wb2", "label": b("Swollen, red or painful", "வீக்கம், சிவப்பு அல்லது வலி உள்ளது"), "exams": ["wound"]},
                    {"id": "wb3", "label": b("Heavy bleeding that will not stop", "நிற்காத அதிக ரத்தப்போக்கு"), "emergency": True},
                    _none_choice(),
                ],
            },
            {
                "id": "wound_context",
                "text": b("Was it caused by a dirty or rusty object, and can you move the area normally?", "துருப்பிடித்த அல்லது அழுக்கான பொருளால் ஏற்பட்டதா, அந்தப் பகுதியை சாதாரணமாக அசைக்க முடிகிறதா?"),
                "choices": [
                    {"id": "wc1", "label": b("Clean object, moves normally", "சுத்தமான பொருள், நன்றாக அசைக்க முடிகிறது")},
                    {"id": "wc2", "label": b("Dirty/rusty object or unsure tetanus", "அழுக்கான பொருள் / தடுப்பூசி தேவை")},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "burn",
        "title": b("Burn Injury", "தீக்காயம்"),
        "triage_id": "burn_care",
        "exams": ["burn"],
        "keywords": (
            "burn", "burned", "burnt", "scald", "hot water", "fire", "steam", "blister",
            "தீக்காயம்", "சூடு", "கொப்புளம்", "theekayam",
        ),
        "questions": [
            {
                "id": "burn_cause",
                "text": b("How did the burn happen (hot liquid, flame, or hot object), and are there blisters?", "தீக்காயம் எப்படி ஏற்பட்டது (சூடான நீர், நெருப்பு, அல்லது சூடான பொருள்), கொப்புளங்கள் உள்ளதா?"),
                "choices": [
                    {"id": "bc1", "label": b("Small surface burn or redness", "சிறிய தீக்காயம் / சிவப்பு"), "exams": ["burn"]},
                    {"id": "bc2", "label": b("Small blisters present", "சிறிய கொப்புளங்கள் உள்ளன"), "exams": ["burn"]},
                    {"id": "bc3", "label": b("Large burn, face/airway or chemical", "பெரிய தீக்காயம் / முகம் அல்லது ரசாயனம்"), "emergency": True},
                    _none_choice(),
                ],
            },
            {
                "id": "burn_cool",
                "text": b("Did you cool the area with running water, and is the pain controlled?", "தீக்காயத்தை குளிர்ந்த நீரில் கழுவினீர்களா, வலி இப்போது குறைவாக உள்ளதா?"),
                "choices": [
                    {"id": "bco1", "label": b("Yes, cooled with water", "ஆம், தண்ணீரில் கழுவினேன்")},
                    {"id": "bco2", "label": b("Painful / burning sensation now", "இப்போது எரிச்சல் / வலி உள்ளது")},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "allergy",
        "title": b("Allergy / Skin Rash", "அலர்ஜி / தோல் தடிப்பு"),
        "triage_id": "allergy_care",
        "exams": ["allergy"],
        "keywords": (
            "allergy", "allergic", "rash", "rashes", "skin", "itch", "itching", "itchy", "hives", "redness", "swelling",
            "அலர்ஜி", "ஒவ்வாமை", "தோல்", "அரிப்பு", "தடிப்பு", "சிவப்பு", "arippu", "thol",
        ),
        "questions": [
            {
                "id": "allergy_feel",
                "text": b("Where is the allergy or rash, and is it itchy, red, or spreading?", "அலர்ஜி அல்லது தடிப்பு எங்கே உள்ளது, அரிப்பு, சிவப்பு, அல்லது பரவுதல் உள்ளதா?"),
                "choices": [
                    {"id": "af1", "label": b("Itchy rash or red patches", "அரிப்பு / சிவப்பு தடிப்பு"), "exams": ["allergy"]},
                    {"id": "af2", "label": b("Started after food, medicine or soap", "உணவு / மருந்து / சோப்பிற்குப் பிறகு வந்தது"), "exams": ["allergy"]},
                    {"id": "af3", "label": b("Lip/tongue swelling or trouble breathing", "உதடு/நாக்கு வீக்கம் அல்லது மூச்சுச் சிரமம்"), "emergency": True},
                    _none_choice(),
                ],
            },
            {
                "id": "allergy_fever",
                "text": b("Do you also have fever, or have you applied any cream or taken allergy medicine?", "இதனுடன் காய்ச்சல் உள்ளதா, அல்லது ஏதாவது க்ரீம், மருந்து எடுத்தீர்களா?"),
                "choices": [
                    {"id": "alv1", "label": b("Skin rash only, no fever", "தோல் தடிப்பு மட்டும், காய்ச்சல் இல்லை")},
                    {"id": "alv2", "label": b("Also have fever", "காய்ச்சலும் உள்ளது"), "exams": ["allergy", "oral"]},
                    _none_choice(),
                ],
            },
        ],
    },
    {
        "id": "limb_pain",
        "title": b("Knee, Leg, Hand or Joint Pain", "முழங்கால், கால், கை அல்லது மூட்டு வலி"),
        "triage_id": "limb_pain_care",
        "exams": ["pain_area"],
        "keywords": (
            "hand pain", "arm pain", "wrist pain", "finger pain", "shoulder pain", "elbow pain",
            "leg pain", "knee pain", "ankle pain", "foot pain", "joint pain", "back pain", "neck pain",
            "muscle pain", "body pain", "sprain", "swollen hand", "swollen leg", "knee", "swollen knee",
            "கை வலி", "கால் வலி", "முழங்கால் வலி", "மூட்டு வலி", "முதுகு வலி", "கழுத்து வலி", "உடல் வலி",
            "kai vali", "kaal vali", "muttu vali", "mudhugu vali", "udal vali",
        ),
        "questions": [
            {
                "id": "limb_side",
                "text": b("Which side is the pain on: left side, right side, or both sides?", "வலி எந்தப் பக்கத்தில் உள்ளது: இடது பக்கம், வலது பக்கம், அல்லது இரண்டு பக்கமுமா?"),
                "choices": [
                    {"id": "ls_left", "label": b("Left side", "இடது பக்கம்"), "exams": ["pain_area"]},
                    {"id": "ls_right", "label": b("Right side", "வலது பக்கம்"), "exams": ["pain_area"]},
                    {"id": "ls_both", "label": b("Both sides", "இரண்டு பக்கமும்"), "exams": ["pain_area"]},
                    _none_choice("Center / Back or neck", "நடுப் பகுதி / முதுகு அல்லது கழுத்து"),
                ],
            },
            {
                "id": "limb_cause",
                "text": b("What do you think caused this pain?", "இந்த வலிக்கு என்ன காரணம் என்று நினைக்கிறீர்கள்?"),
                "choices": [
                    {"id": "lc_fall", "label": b("Fall, twist or sprain", "விழுந்தது, சுளுக்கு அல்லது அடிபட்டது"), "exams": ["pain_area"]},
                    {"id": "lc_strain", "label": b("Heavy work, walking or lifting", "அதிக வேலை, நடை அல்லது பாரம் தூக்கியது"), "exams": ["pain_area"]},
                    {"id": "lc_sudden", "label": b("Started suddenly without injury", "காயம் இல்லாமல் திடீரெனத் தொடங்கியது"), "exams": ["pain_area"]},
                    _none_choice("Not sure / Other cause", "தெரியவில்லை / வேறு காரணம்"),
                ],
            },
            {
                "id": "limb_visible",
                "text": b("Is there swelling, redness, a wound, or difficulty moving it?", "அங்கே வீக்கம், சிவப்பு, காயம் அல்லது அசைக்கச் சிரமம் உள்ளதா?"),
                "choices": [
                    {"id": "lv_swell", "label": b("Swelling or hard to move", "வீக்கம் அல்லது அசைக்கச் சிரமம்"), "exams": ["pain_area"]},
                    {"id": "lv_wound", "label": b("Cut, bruise or open wound", "வெட்டு அல்லது காயம் உள்ளது"), "exams": ["wound"]},
                    {"id": "lv_burn", "label": b("Burn or blister", "தீக்காயம் அல்லது கொப்புளம்"), "exams": ["burn"]},
                    {"id": "lv_allergy", "label": b("Rash or allergic swelling", "தடிப்பு அல்லது அலர்ஜி வீக்கம்"), "exams": ["allergy"]},
                    _none_choice("None / Pain only", "இல்லை / வலி மட்டும்"),
                ],
            },
        ],
    },
]

GENERAL_MODULE = {
    "id": "general",
    "title": b("General Checkup", "பொதுப் பரிசோதனை"),
    "triage_id": "all",
    "exams": ["breathing", "oral", "eye", "ecg"],
    "questions": [
        {
            "id": "gen_area",
            "text": b("Which area is troubling you most today?", "இன்று எந்தப் பகுதியில் உங்களுக்கு அதிக சிரமம் உள்ளது?"),
            "choices": [
                {"id": "g1", "label": b("Fever, mouth or throat", "காய்ச்சல், வாய் அல்லது தொண்டை"), "category": "fever", "exams": ["oral", "breathing"]},
                {"id": "g2", "label": b("Headache or eyes", "தலைவலி அல்லது கண்"), "category": "eye", "exams": ["eye", "breathing"]},
                {"id": "g3", "label": b("Chest or breathing", "நெஞ்சு அல்லது மூச்சு"), "category": "chest_heart", "exams": ["ecg", "breathing"]},
                {"id": "g4", "label": b("Wound, burn or allergy", "காயம், தீக்காயம் அல்லது அலர்ஜி"), "category": "allergy", "exams": ["allergy", "wound", "burn"]},
                _none_choice("Full general checkup", "முழு பொதுப் பரிசோதனை"),
            ],
        },
        {
            "id": "gen_duration",
            "text": b("When did this start, and is it getting better or worse?", "இது எப்போது தொடங்கியது, இப்போது குறைந்துள்ளதா அல்லது அதிகமாக உள்ளதா?"),
            "choices": [
                {"id": "gd1", "label": b("Started today / yesterday", "இன்று / நேற்று தொடங்கியது")},
                {"id": "gd2", "label": b("Several days, getting worse", "சில நாட்களாக அதிகரிக்கிறது")},
                _none_choice(),
            ],
        },
    ],
}

MODULES_BY_ID = {m["id"]: m for m in SYMPTOM_MODULES}


def extract_stt_text(stt_result: dict) -> str:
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


def _is_none_answer(text: str, choice_id: str | None) -> bool:
    if choice_id == "none":
        return True
    norm = re.sub(r"[^\w\s\u0b80-\u0bff]+", " ", (text or "").lower()).strip()
    return norm in NONE_WORDS


def _match_choice(text: str, choices: list[dict], choice_id: str | None = None) -> dict | None:
    if choice_id:
        for ch in choices:
            if ch["id"] == choice_id:
                return ch
    norm = re.sub(r"[^\w\s\u0b80-\u0bff]+", " ", (text or "").lower()).strip()
    if not norm:
        return None
    if norm in NONE_WORDS:
        for ch in choices:
            if ch.get("is_none"):
                return ch
    # If choices carry symptom categories (opening question), match symptom keywords first
    # so "knee pain" routes to limb_pain rather than matching "pain" in chest_heart.
    if any(ch.get("category") for ch in choices):
        sym_mods, _ = detect_symptoms(norm)
        if sym_mods:
            for ch in choices:
                if ch.get("category") == sym_mods[0]:
                    return ch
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
    """Standard 2-3 question bilingual intake per symptom, with explicit 'None / No other symptoms' support."""

    def __init__(self, cfg: Config = CONFIG, language: str = "auto", patient_id: str | None = None):
        self.cfg = cfg
        self.interview_id = uuid.uuid4().hex[:12]
        self.requested_language = language if language in ("en", "ta", "auto") else "auto"
        self.active_language = "ta" if language == "ta" else "en"
        self.patient_id = (patient_id or "").strip()[:64] or None
        self.started_at = time.time()
        self.updated_at = self.started_at
        self.status = "awaiting_complaint"  # awaiting_complaint | questioning | ready | emergency
        self.matched_categories: list[str] = []
        self.matched_keywords: dict[str, list[str]] = {}
        self.chosen_exams: list[str] | None = None
        self.fallback_used = False
        self.emergency_escalated = False
        self.warning_signs: list[str] = []
        self.queue: list[dict] = []
        self.asked_ids: set[str] = set()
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

    def _enqueue_module(self, mod: dict):
        for q in mod["questions"]:
            if q["id"] not in self.asked_ids and all(x["id"] != q["id"] for x in self.queue):
                self.queue.append({**q, "category": mod["id"]})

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
        is_none = _is_none_answer(transcript_text, picked["id"] if picked else choice_id)
        spoken_or_label = transcript_text or (pick_text(picked["label"], self.active_language) if picked else "")

        self.qa.append({
            "question_id": cur_id,
            "category": cur.get("category", "general"),
            "question_en": cur["text"]["en"],
            "question_ta": cur["text"]["ta"],
            "question_shown": pick_text(cur["text"], self.active_language),
            "transcript_text": spoken_or_label,
            "choice_id": picked["id"] if picked else ("none" if is_none else None),
            "source": source,
            "detected_language": detected_lang,
            "language_confidence": (stt_result or {}).get("language_confidence"),
            "answered_at": _iso(self.updated_at),
        })
        self.asked_ids.add(cur_id)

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
            doc = self.to_dict()
            self.save()
            supabase_conv.sync_conversation_turn_async(doc, self.qa[-1], len(self.qa), self.cfg)
            return self.snapshot()

        # 2. If user answered "None / No other symptoms" during follow-up, don't re-route or add unrelated modules
        if not is_none:
            self._record_keywords(spoken_or_label)
            if picked and picked.get("category") and picked["category"] != "general":
                cat = picked["category"]
                if cat not in self.matched_categories:
                    self.matched_categories.append(cat)
                self.matched_keywords.setdefault(cat, [])
                lbl_txt = pick_text(picked["label"], self.active_language)
                if lbl_txt not in self.matched_keywords[cat]:
                    self.matched_keywords[cat].append(lbl_txt)
            if picked and picked.get("exams"):
                self.chosen_exams = list(picked["exams"])

        # 3. On opening complaint -> queue the 2-3 standard questions for the primary matched symptom (or general)
        if cur_id == OPENING_QUESTION["id"]:
            if self.matched_categories:
                self.fallback_used = False
                primary = MODULES_BY_ID[self.matched_categories[0]]
                self._enqueue_module(primary)
            else:
                self.fallback_used = True
                self._enqueue_module(GENERAL_MODULE)
        elif not is_none and cur.get("category") == "general" and self.matched_categories:
            # If general question narrowed into a specific symptom, replace remaining general questions with that symptom's
            self.fallback_used = False
            self.queue = [q for q in self.queue if q.get("category") != "general"]
            self._enqueue_module(MODULES_BY_ID[self.matched_categories[0]])

        if self.queue:
            self.current_question = self.queue.pop(0)
            self.status = "questioning"
        else:
            self.current_question = None
            self.status = "ready"
        doc = self.to_dict()
        self.save()
        supabase_conv.sync_conversation_turn_async(doc, self.qa[-1], len(self.qa), self.cfg)
        return self.snapshot()

    def skip_question(self) -> dict:
        self.updated_at = time.time()
        if self.queue:
            self.current_question = self.queue.pop(0)
            self.status = "questioning"
        else:
            self.current_question = None
            self.status = "ready"
        doc = self.to_dict()
        self.save()
        supabase_conv.sync_conversation_turn_async(doc, self.qa[-1], len(self.qa), self.cfg)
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
            "language": self.active_language,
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
                        "is_none": bool(c.get("is_none")),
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
            "remaining_questions": len(self.queue),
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

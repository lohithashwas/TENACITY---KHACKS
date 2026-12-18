from .demo import camera_check_steps
from .breathing import breathing_steps
from .ecg import ecg_steps
from .eye import eye_steps
from .oral import mouth_steps, oral_steps, tongue_steps
from .skin import allergy_steps, burn_steps, pain_area_steps, wound_steps

# Registry of available examinations. Later waves add their own entries here.
# Each builder takes an ExamContext and returns a list of Steps.
EXAMS = {
    "ecg": {
        "title": "ECG electrodes",
        "blurb": "Place three coloured electrodes on the marked places, guided by the camera.",
        "build": ecg_steps,
    },
    "eye": {
        "title": "Eye examination",
        "blurb": "Follow a dot with your eyes while the camera takes pictures of your eyes.",
        "build": eye_steps,
    },
    "breathing": {
        "title": "Breathing",
        "blurb": "Sit upright and breathe slowly with the guide while the camera watches.",
        "build": breathing_steps,
    },
    "oral": {
        "title": "Mouth and tongue photos",
        "blurb": "Two photos: your open mouth, then your tongue.",
        "build": oral_steps,
    },
    "mouth": {
        "title": "Mouth photo",
        "blurb": "One photo of your open mouth.",
        "build": mouth_steps,
    },
    "tongue": {
        "title": "Tongue photo",
        "blurb": "One photo of your tongue.",
        "build": tongue_steps,
    },
    "wound": {
        "title": "Wound / Injury photo",
        "blurb": "Show the wound or injured area to the camera for capture.",
        "build": wound_steps,
    },
    "burn": {
        "title": "Burn photo",
        "blurb": "Show the burn area to the camera for capture.",
        "build": burn_steps,
    },
    "allergy": {
        "title": "Allergy / Skin Rash photo",
        "blurb": "Show the allergy, rash, or itchy skin area to the camera.",
        "build": allergy_steps,
    },
    "pain_area": {
        "title": "Pain Area photo (Knee / Leg / Hand)",
        "blurb": "Show the painful knee, leg, hand, or joint area to the camera.",
        "build": pain_area_steps,
    },
    "camera_check": {
        "title": "Camera check",
        "blurb": "Checks that the camera can see your face, hand and shoulders.",
        "build": camera_check_steps,
    },
}

# Pre-examination symptom / reason intake pathways: determines which exams are shown and in what order.
TRIAGE_OPTIONS = [
    {
        "id": "fever",
        "title": "Fever / Cold / Cough",
        "blurb": "High temperature, cough, congestion, or feeling unwell.",
        "icon": "thermometer",
        "exams": ["oral", "breathing"],
    },
    {
        "id": "headache",
        "title": "Headache / Dizziness / Vision",
        "blurb": "Headache, eye strain, blurred vision, or lightheadedness.",
        "icon": "eye",
        "exams": ["eye", "breathing"],
    },
    {
        "id": "chest_heart",
        "title": "Chest Pain / Heart / Palpitations",
        "blurb": "Chest discomfort, racing heartbeat, or shortness of breath.",
        "icon": "heart",
        "exams": ["ecg", "breathing"],
    },
    {
        "id": "breathing_issue",
        "title": "Breathing Trouble / Wheezing",
        "blurb": "Difficulty catching your breath or chest tightness.",
        "icon": "lungs",
        "exams": ["breathing", "ecg"],
    },
    {
        "id": "sore_throat",
        "title": "Sore Throat / Mouth / Tongue",
        "blurb": "Throat pain, mouth sores, or tongue examination.",
        "icon": "mouth",
        "exams": ["oral", "mouth", "tongue"],
    },
    {
        "id": "eye_check",
        "title": "Eye Pain / Redness / Checkup",
        "blurb": "Eye irritation, redness, or gaze and eye imaging.",
        "icon": "eye",
        "exams": ["eye"],
    },
    {
        "id": "wound_care",
        "title": "Wound / Cut / Injury",
        "blurb": "Cut, scrape, or physical injury.",
        "icon": "wound",
        "exams": ["wound"],
    },
    {
        "id": "burn_care",
        "title": "Burn Injury",
        "blurb": "Thermal, scald, or surface burn.",
        "icon": "burn",
        "exams": ["burn"],
    },
    {
        "id": "allergy_care",
        "title": "Allergy / Skin Rash",
        "blurb": "Allergic rash, hives, itching, or redness.",
        "icon": "allergy",
        "exams": ["allergy"],
    },
    {
        "id": "limb_pain_care",
        "title": "Knee / Leg / Hand / Joint Pain",
        "blurb": "Pain, sprain, or swelling in knee, leg, hand, arm, or joint.",
        "icon": "pain_area",
        "exams": ["pain_area"],
    },
    {
        "id": "all",
        "title": "General Checkup (All Exams)",
        "blurb": "View every available station examination.",
        "icon": "checklist",
        "exams": ["ecg", "breathing", "eye", "oral", "mouth", "tongue", "wound", "burn", "allergy", "pain_area", "camera_check"],
    },
]

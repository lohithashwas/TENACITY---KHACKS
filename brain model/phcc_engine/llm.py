"""Optional local Qwen summary through Ollama. It only rewords numbered facts."""
import json, os, re, urllib.request

MODEL = os.environ.get("PHCC_MODEL", "qwen3.5:4b")
URL = "http://127.0.0.1:11434/api/chat"  # this machine only
BANNED = r"\b(you have|diagnosed with|(is|been) confirmed|prescri\w*|dose|tablets?|nothing to worry|no need to|healthy|ruled out)\b"
SCHEMA = {"type": "object", "required": ["sentences"], "properties": {"sentences": {"type": "array", "items": {
    "type": "object", "required": ["text", "facts"], "properties": {
        "text": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}}}}}}}
STYLE = {"doctor": "concise clinical English", "healthcare worker": "short practical English",
         "patient": "very simple, calm English"}

def facts_for(record, audience):
    """No patient ID, no dates, no scores."""
    facts = [i["plain" if audience == "patient" else "text"] for i in record["insights"] if i["level"] != "info" or audience != "patient"]
    if record["complaints"]:
        facts.append("Patient reports: " + ", ".join(record["complaints"]))
    for f in record["findings"]:
        if not f["flagged"] or f["model"] == "tongue":
            continue
        facts.append(f"The computer check suggests possible {f['top']}. A clinician needs to check it.")
        info = f["explanation"]
        if info:
            facts.append(info["fact"])
            present = [n for n, x in info["factors"].items() if x["state"] == "present"]
            if present:
                facts.append(f"Possible contributing factors for {f['top']} in the record: {', '.join(present)}.")
    return {f"F{i}": text for i, text in enumerate(facts, 1)}

def check(sentences, facts, vocabulary):
    """Return the first problem found, or None."""
    if not sentences:
        return "empty answer"
    for s in sentences:
        text, ids = s["text"], s["facts"]
        if not ids or any(i not in facts for i in ids):
            return "sentence without a valid source fact"
        source = " ".join(facts[i] for i in ids).lower()
        low = text.lower()
        if set(re.findall(r"\d+", low)) - set(re.findall(r"\d+", source)):
            return "number not in the facts"
        if re.search(BANNED, low):
            return "unsafe wording"
        if any(term in low and term not in source for term in vocabulary):
            return "medical term not in the cited facts"
    return None

def vocabulary():
    from engine import KB
    words = set()
    for name, topic in KB.items():
        words.add(name.replace("_", " "))
        for terms in topic["factors"].values():
            words.update(terms)
    return words | {"glaucoma", "cancer", "infection", "psoriasis", "ulcer", "kidney", "liver", "heart", "antibiotic", "surgery", "insulin"}

def ollama(prompt):
    body = {"model": MODEL, "stream": False, "think": False, "format": SCHEMA,
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 600},
            "messages": [{"role": "user", "content": prompt}]}
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as reply:
        return json.load(reply)["message"]["content"]

def summarise(record, audience, send=ollama):
    """Return (sentences, None) or (None, reason). Never raises for model trouble."""
    facts = facts_for(record, audience)
    if not facts:
        return None, "no facts to summarise"
    prompt = (f"Write at most 5 sentences in {STYLE[audience]} using ONLY these facts. "
              "Add nothing. Do not diagnose or advise treatment. For every sentence list the fact ids it uses. "
              'Answer as JSON: {"sentences":[{"text":"...","facts":["F1"]}]}\n'
              + "\n".join(f"{k}: {v}" for k, v in facts.items()))
    try:
        sentences = json.loads(send(prompt))["sentences"]
        problem = check(sentences, facts, vocabulary())
    except Exception as error:
        return None, f"model unavailable or bad answer ({type(error).__name__})"
    return (None, problem) if problem else (sentences, None)

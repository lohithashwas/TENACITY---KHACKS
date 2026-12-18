"""Aadhaar-number extraction from OCR items. Never invents or repairs digits."""
from dataclasses import dataclass, field
import re

KEYWORDS = ("aadhaar", "aadhar", "uidai", "unique identification",
            "government of india", "आधार", "भारत सरकार")
_RX = re.compile(r"(?<!\d)(\d{4})[ \-]?(\d{4})[ \-]?(\d{4})(?!\d)")
_VID = re.compile(r"(?<!\d)\d{4}[ \-]?\d{4}[ \-]?\d{4}[ \-]?\d{4}(?!\d)")  # 16-digit Virtual ID: excluded

_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],
      [4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],
      [8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
      [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]
_INV = [0,4,3,2,1,5,6,7,8,9]


def checksum_ok(num: str) -> bool:
    """Verhoeff pattern check. Only a hint for OCR misreads, NOT proof of validity."""
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(payload: str) -> str:  # used by tests to build synthetic numbers
    c = 0
    for i, ch in enumerate(reversed(payload)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def valid_format(num: str) -> bool:
    return bool(re.fullmatch(r"[2-9]\d{11}", num))


@dataclass
class Candidate:
    digits: str
    conf: float


@dataclass
class Extraction:
    status: str = "unreadable"          # ok | low_confidence | ambiguous | unreadable
    candidates: list = field(default_factory=list)
    likely_aadhaar: bool = False
    warnings: list = field(default_factory=list)


def _split_tokens(items):
    """Numbers printed as three separate 4-digit OCR boxes on one row."""
    toks = []
    for it in items:
        t = it["text"].strip()
        if re.fullmatch(r"\d{4}", t):
            ys = [p[1] for p in it["box"]]; xs = [p[0] for p in it["box"]]
            toks.append((sum(ys) / len(ys), max(ys) - min(ys), min(xs), t, it["conf"]))
    toks.sort(key=lambda z: z[0])
    rows = []
    for tk in toks:
        if rows and abs(tk[0] - rows[-1][0][0]) < 0.6 * max(tk[1], 1):
            rows[-1].append(tk)
        else:
            rows.append([tk])
    out = []
    for row in rows:
        row.sort(key=lambda z: z[2])
        if len(row) == 3:
            out.append(("".join(r[3] for r in row), min(r[4] for r in row)))
    return out


def extract_aadhaar(items) -> Extraction:
    ex = Extraction()
    found, ignored = {}, False

    def add(d, conf):
        nonlocal ignored
        if not valid_format(d):
            ignored = True
            return
        found[d] = max(conf, found.get(d, 0.0))

    for it in items:
        t = _VID.sub(" ", it["text"])
        for m in _RX.finditer(t):
            add("".join(m.groups()), it["conf"])
    for d, c in _split_tokens(items):
        add(d, c)

    full = " ".join(it["text"] for it in items).lower()
    ex.likely_aadhaar = any(k in full for k in KEYWORDS)
    if not ex.likely_aadhaar:
        ex.warnings.append("Could not confirm this looks like an Aadhaar card.")
    if ignored:
        ex.warnings.append("A 12-digit sequence with an invalid leading digit (0 or 1) was ignored.")

    ex.candidates = [Candidate(d, c) for d, c in sorted(found.items(), key=lambda kv: -kv[1])]
    if not ex.candidates:
        ex.status = "unreadable"
        ex.warnings.append("No 12-digit number found. Retake the photo or type the number manually.")
    elif len(ex.candidates) > 1:
        ex.status = "ambiguous"
        ex.warnings.append("Multiple possible numbers found. Enter the correct one after checking the card.")
    else:
        c = ex.candidates[0]
        if c.conf >= 0.90 and checksum_ok(c.digits):
            ex.status = "ok"
        else:
            ex.status = "low_confidence"
            if not checksum_ok(c.digits):
                ex.warnings.append("Digits do not match the expected check pattern; a digit may be misread.")
    return ex

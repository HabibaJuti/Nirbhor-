"""Turns a transcript into structured data (digits, names, commands, places).

Pure Python, no models, no network: fully testable. Speech *recognition* lives in stt.py;
this module only interprets text, and never executes anything. Sensitive intents are always
returned with requires_confirmation=True and the UI must confirm before acting.
"""
import re
import unicodedata

from ..security import normalize_phone, to_en_digits

_WORDS = {
    "শূন্য": 0, "জিরো": 0, "zero": 0, "oh": 0,
    "এক": 1, "one": 1, "দুই": 2, "দুই": 2, "দু": 2, "two": 2,
    "তিন": 3, "three": 3, "চার": 4, "four": 4,
    "পাঁচ": 5, "পাচ": 5, "five": 5, "ছয়": 6, "ছয়": 6, "ছয়": 6, "six": 6,
    "সাত": 7, "seven": 7, "আট": 8, "eight": 8, "নয়": 9, "নয়": 9, "নয়": 9, "nine": 9,
}
_MULT = {"ডাবল": 2, "double": 2, "ট্রিপল": 3, "triple": 3}


def _n(t):
    return unicodedata.normalize("NFC", t)


_WORDS = {_n(k): v for k, v in _WORDS.items()}
_MULT = {_n(k): v for k, v in _MULT.items()}


def extract_digits(text):
    """'জিরো এক সাত ডাবল এক' / '০১৭১১' / 'zero one seven' -> digit string.
    Tokenises on whitespace/punctuation (NOT \\w: Bengali vowel signs are not \\w characters)."""
    text = _n(to_en_digits((text or "").lower()))
    out, mult = [], 1
    for tok in re.split(r"[\s,.\-।;:!?\"'“”]+", text):
        if not tok:
            continue
        if tok.isdigit():
            out.append(tok)
            mult = 1
        elif tok in _MULT:
            mult = _MULT[tok]
        elif tok in _WORDS:
            out.append(str(_WORDS[tok]) * mult)
            mult = 1
    return "".join(out)


def parse_phone(text):
    digits = extract_digits(text)
    phone = normalize_phone(digits)
    return {"value": phone or digits, "valid": bool(phone), "spoken": text}


def parse_pin(text):
    d = extract_digits(text)
    return {"value": d[:4] if len(d) == 4 else d, "valid": len(d) == 4}


_NAME_PREFIX = re.compile(
    r"^\s*(আমার\s+নাম|আমি|আমার\s+নামটি|my\s+name\s+is|i\s+am|this\s+is)\s+", re.I)
_NAME_SUFFIX = re.compile(r"\s*(হই|হয়|বলছি|।|\.)\s*$")


def parse_name(text):
    name = _NAME_SUFFIX.sub("", _NAME_PREFIX.sub("", (text or "").strip()))
    name = re.sub(r"\s+", " ", name).strip(" ,.।")
    return {"value": name, "valid": 2 <= len(name) <= 80}


# ---- commands ----
INTENTS = {
    "show_jobs": ["কাজ খুঁজ", "নতুন কাজ", "কাজের অনুরোধ", "find work", "job requests"],
    "show_my_work": ["আমার কাজ", "my work"],
    "show_bookings": ["আমার বুকিং", "বুকিং দেখাও", "বুকিং", "my bookings", "bookings"],
    "show_money": ["আমার টাকা", "টাকা দেখাও", "আয়", "লেনদেন", "my money", "earnings"],
    "sos": ["জরুরি সাহায্য", "জরুরি", "বাঁচাও", "বিপদ", "emergency", "help me", "sos"],
    "accept": ["গ্রহণ", "রাজি", "হ্যাঁ", "হা ", "করব", "করবো", "accept", "yes"],
    "reject": ["প্রত্যাখ্যান", "প্রত্যাখান", "রাজি না", "করব না", "করবো না", "না ", "reject", "decline", "no "],
}
SENSITIVE = {"accept", "reject", "sos"}
NEGATIONS = ("না", "no", "not")


def parse_command(text):
    t = " " + (text or "").lower().strip() + " "
    hits = {}
    for intent, words in INTENTS.items():
        n = sum(1 for w in words if w in t)
        if n:
            hits[intent] = n
    # "রাজি না" / "করব না" contain accept words but mean reject
    # explicit negated acceptance ("I will not do it") means reject. A sentence that contains BOTH an
    # accept word and a reject word is left ambiguous on purpose (see below).
    if any(w in t for w in ("রাজি না", "করব না", "করবো না")):
        hits.pop("accept", None)
    if "accept" in hits and "reject" in hits:
        return {"intent": None, "ambiguous": True, "spoken": text, "requires_confirmation": True}
    if not hits:
        return {"intent": None, "ambiguous": False, "spoken": text, "requires_confirmation": True}
    best = sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))
    if len(best) > 1 and best[0][1] == best[1][1] and not ({best[0][0], best[1][0]} <= {"show_jobs", "show_my_work"}):
        # tie between unrelated intents: do not guess
        return {"intent": None, "ambiguous": True, "spoken": text, "requires_confirmation": True}
    intent = best[0][0]
    if intent == "show_jobs" and "show_my_work" in hits:
        intent = "show_my_work"
    return {"intent": intent, "ambiguous": False, "spoken": text,
            "requires_confirmation": intent in SENSITIVE}


def match_locations(text, locations):
    """Find places whose Bangla or English name occurs in the spoken text. `locations` is an iterable
    of Location rows. Returns a list of candidate dicts, longest/most specific names first."""
    low = (text or "").lower()
    found = []
    for loc in locations:
        for nm in (loc.name_bn, loc.name_en):
            if nm and nm.lower() in low:
                found.append({"id": loc.id, "kind": loc.kind, "name_bn": loc.name_bn,
                              "name_en": loc.name_en, "parent_id": loc.parent_id})
                break
    found.sort(key=lambda x: -len(x["name_bn"]))
    return found


def interpret(kind, text, locations=None, min_confidence=None, confidence=1.0):
    """Single entry point used by the API. Always returns a JSON-safe dict."""
    kind = kind or "text"
    if kind == "phone":
        res = parse_phone(text)
    elif kind == "pin":
        res = parse_pin(text)
    elif kind == "name":
        res = parse_name(text)
    elif kind == "command":
        res = parse_command(text)
    elif kind == "location":
        cands = match_locations(text, locations or [])
        res = {"value": (cands[0]["name_bn"] if cands else ""), "valid": bool(cands), "candidates": cands[:5]}
    else:  # address / area / review / free text: pass through
        res = {"value": (text or "").strip(), "valid": bool((text or "").strip())}
    res["kind"] = kind
    res["confidence"] = confidence
    # never act on uncertain recognition
    uncertain = min_confidence is not None and confidence < min_confidence
    res["uncertain"] = uncertain
    if uncertain:
        res["requires_confirmation"] = True
    return res

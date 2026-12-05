"""Bengali/English strings. Shared UI strings live in translations/*.json, page text uses tr(bn, en)."""
import json
import os

from flask import g, session

_DIR = os.path.join(os.path.dirname(__file__), "translations")
_CACHE = {}


def _load(lang):
    if lang not in _CACHE:
        with open(os.path.join(_DIR, f"{lang}.json"), encoding="utf8") as f:
            _CACHE[lang] = json.load(f)
    return _CACHE[lang]


def current_lang():
    if getattr(g, "user", None) and g.user.lang in ("bn", "en") and "lang" not in session:
        return g.user.lang
    return session.get("lang", "bn")  # Bengali is the default


def t(key):
    lang = current_lang()
    return _load(lang).get(key) or _load("en").get(key) or key


def tr(bn, en):
    return bn if current_lang() == "bn" else en


def bn_num(value):
    s = str(value)
    return s.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if current_lang() == "bn" else s


def taka(value):
    try:
        return "৳ " + bn_num(f"{int(value or 0):,}")
    except (TypeError, ValueError):
        return "৳ " + bn_num(0)

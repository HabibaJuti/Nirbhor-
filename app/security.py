"""PIN/phone helpers, encryption at rest for NID numbers, upload validation, login throttling."""
import base64
import hashlib
import os
import re
import time
import uuid
from collections import defaultdict, deque
from functools import wraps
from io import BytesIO

from cryptography.fernet import Fernet, InvalidToken
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from PIL import Image
from werkzeug.security import check_password_hash, generate_password_hash

BN_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
EN_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def to_en_digits(s):
    return (s or "").translate(BN_TO_EN)


def normalize_phone(raw):
    """Return 01XXXXXXXXX or None. Accepts Bengali digits, +880, spaces, dashes."""
    s = re.sub(r"[\s\-()]", "", to_en_digits(raw or ""))
    if s.startswith("+880"):
        s = "0" + s[4:]
    elif s.startswith("880") and len(s) == 13:
        s = "0" + s[3:]
    return s if re.fullmatch(r"01[3-9]\d{8}", s) else None


def valid_pin(pin):
    return bool(re.fullmatch(r"\d{4}", to_en_digits(pin or "")))


def hash_pin(pin):
    return generate_password_hash(to_en_digits(pin))


def check_pin(pin_hash, pin):
    return check_password_hash(pin_hash, to_en_digits(pin or ""))


# ---- NID number encryption (key derived from SECRET_KEY) ----
def _fernet():
    key = base64.urlsafe_b64encode(hashlib.sha256(current_app.config["SECRET_KEY"].encode()).digest())
    return Fernet(key)


def encrypt_text(t):
    return _fernet().encrypt(t.encode()).decode() if t else None


def decrypt_text(t):
    if not t:
        return None
    try:
        return _fernet().decrypt(t.encode()).decode()
    except InvalidToken:
        return None


def valid_nid(n):
    n = to_en_digits(n or "").strip()
    return n if re.fullmatch(r"\d{10}|\d{13}|\d{17}", n) else None


# ---- uploads ----
def save_private_image(file_storage, subdir):
    """Validate, strip EXIF (incl. GPS) by re-encoding, store outside static/. Returns relative path."""
    if not file_storage or not file_storage.filename:
        raise ValueError("no_file")
    ext = file_storage.filename.rsplit(".", 1)[-1].lower()
    if ext not in current_app.config["ALLOWED_IMAGE_EXT"]:
        raise ValueError("bad_type")
    data = file_storage.read()
    try:
        img = Image.open(BytesIO(data))
        img.verify()
        img = Image.open(BytesIO(data)).convert("RGB")
    except Exception:
        raise ValueError("bad_image")
    img.thumbnail((1600, 1600))
    rel = os.path.join(subdir, uuid.uuid4().hex + ".jpg")
    full = os.path.join(current_app.config["PRIVATE_UPLOAD_DIR"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    img.save(full, "JPEG", quality=85)  # re-encoded: metadata dropped
    return rel


# ---- IP throttle (in-memory, per process; fine for a single free-tier dyno) ----
_ip_hits = defaultdict(deque)


def ip_throttled():
    now = time.time()
    q = _ip_hits[request.remote_addr or "?"]
    while q and now - q[0] > 600:
        q.popleft()
    return len(q) >= current_app.config["IP_LOGIN_LIMIT"]


def ip_record():
    _ip_hits[request.remote_addr or "?"].append(time.time())


# ---- auth decorators ----
def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not g.user:
            return redirect(url_for("auth.login", next=request.path))
        return f(*a, **kw)
    return wrapper


def role_required(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if not g.user:
                return redirect(url_for("auth.login", next=request.path))
            if g.user.role not in roles:  # server-side authorization, never trusts the UI
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco

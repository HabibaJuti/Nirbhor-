"""Nirbhor configuration. Every secret comes from environment variables (see .env.example)."""
import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _load_dotenv():
    """Tiny .env reader so Windows users only edit a file. Real environment variables win."""
    path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.split(" #")[0].strip().strip('"'))


_load_dotenv()


def _db_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
        return "sqlite:///" + os.path.join(BASE_DIR, "instance", "nirbhor.db")
    # Render / Supabase / Neon give postgres:// or postgresql://. Name the driver explicitly (psycopg2),
    # because newer SQLAlchemy versions would otherwise look for a different one (psycopg v3).
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg2://" + url[len(prefix):]
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _db_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    ENV = os.environ.get("APP_ENV", "development")
    DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("APP_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Sensitive identity documents live OUTSIDE static/ and are only served to admins/owners.
    PRIVATE_UPLOAD_DIR = os.environ.get(
        "PRIVATE_UPLOAD_DIR", os.path.join(BASE_DIR, "instance", "private_uploads"))
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    ALLOWED_IMAGE_EXT = {"jpg", "jpeg", "png", "webp"}

    # Login protection
    MAX_FAILED_LOGINS = int(os.environ.get("MAX_FAILED_LOGINS", 5))
    LOCKOUT_MINUTES = int(os.environ.get("LOCKOUT_MINUTES", 15))
    IP_LOGIN_LIMIT = int(os.environ.get("IP_LOGIN_LIMIT", 20))  # attempts / 10 min / IP

    # Money
    PLATFORM_FEE_PERCENT = float(os.environ.get("PLATFORM_FEE_PERCENT", 0))
    PAYMENT_MODE = os.environ.get("PAYMENT_MODE", "sandbox")  # sandbox | live
    BKASH_APP_KEY = os.environ.get("BKASH_APP_KEY")
    BKASH_APP_SECRET = os.environ.get("BKASH_APP_SECRET")
    BKASH_USERNAME = os.environ.get("BKASH_USERNAME")
    BKASH_PASSWORD = os.environ.get("BKASH_PASSWORD")
    NAGAD_MERCHANT_ID = os.environ.get("NAGAD_MERCHANT_ID")
    NAGAD_PUBLIC_KEY = os.environ.get("NAGAD_PUBLIC_KEY")
    NAGAD_PRIVATE_KEY = os.environ.get("NAGAD_PRIVATE_KEY")

    # Voice (all local, no paid API)
    VOICE_ENGINE = os.environ.get("VOICE_ENGINE", "browser")  # browser | whisper | none
    WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "small")
    VOICE_MIN_CONFIDENCE = float(os.environ.get("VOICE_MIN_CONFIDENCE", 0.6))

    AUTO_DEMO = os.environ.get("AUTO_DEMO", "0") == "1"  # seed labelled demo data on first start (demo sites only)

    # Emergency
    EMERGENCY_CONTACT_PHONE = os.environ.get("EMERGENCY_CONTACT_PHONE", "")

    # First admin (used by `flask init-db` if both are set)
    ADMIN_PHONE = os.environ.get("ADMIN_PHONE")
    ADMIN_PIN = os.environ.get("ADMIN_PIN")
    ADMIN_NAME = os.environ.get("ADMIN_NAME", "Admin")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test-secret"
    DEMO_MODE = True
    MAX_FAILED_LOGINS = 3
    IP_LOGIN_LIMIT = 1000
    PRIVATE_UPLOAD_DIR = os.path.join(BASE_DIR, "instance", "test_uploads")

"""All settings that change between your computer and a server live here."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
load_dotenv(BASE_DIR / ".env")


def _secret_key():
    """Use SECRET_KEY if set, otherwise create one once and keep it in instance/."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    INSTANCE_DIR.mkdir(exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
        key_file.chmod(0o600)
    return key_file.read_text().strip()


def _flag(name):
    return os.environ.get(name, "0").lower() in ("1", "true", "yes")


class Config:
    def __init__(self):
        INSTANCE_DIR.mkdir(exist_ok=True)
        self.SECRET_KEY = _secret_key()
        self.SQLALCHEMY_DATABASE_URI = (
            os.environ.get("DATABASE_URL") or f"sqlite:///{INSTANCE_DIR / 'spendwise.db'}"
        )
        self.APP_TIMEZONE = os.environ.get("APP_TIMEZONE") or "Asia/Phnom_Penh"
        self.BEHIND_PROXY = _flag("BEHIND_PROXY")
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_COOKIE_SECURE = _flag("HTTPS_ONLY")
        self.REMEMBER_COOKIE_HTTPONLY = True
        self.REMEMBER_COOKIE_SAMESITE = "Lax"
        self.REMEMBER_COOKIE_SECURE = _flag("HTTPS_ONLY")
        self.REMEMBER_COOKIE_DURATION = timedelta(days=30)
        self.WTF_CSRF_TIME_LIMIT = None  # valid for as long as the session is
        self.MAX_CONTENT_LENGTH = 1024 * 1024
        self.RATELIMIT_STORAGE_URI = "memory://"


class TestConfig(Config):
    __test__ = False

    def __init__(self):
        super().__init__()
        self.TESTING = True
        self.SECRET_KEY = "test"
        self.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        self.WTF_CSRF_ENABLED = False
        self.RATELIMIT_ENABLED = False

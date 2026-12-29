"""All settings that change between your computer and a server live here."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.pool import NullPool

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
load_dotenv(BASE_DIR / ".env")


# Vercel sets this itself. Its servers are temporary: files saved there disappear.
ON_VERCEL = bool(os.environ.get("VERCEL"))


def _secret_key():
    """Use SECRET_KEY if set, otherwise create one once and keep it in instance/."""
    key = os.environ.get("SECRET_KEY")
    if key or ON_VERCEL:
        return key
    INSTANCE_DIR.mkdir(exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
        key_file.chmod(0o600)
    return key_file.read_text().strip()


def _database_url():
    """Use an online database if one is set, otherwise the local SQLite file."""
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if not url:
        if ON_VERCEL:
            return None
        INSTANCE_DIR.mkdir(exist_ok=True)
        return f"sqlite:///{INSTANCE_DIR / 'spendwise.db'}"
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _flag(name):
    return os.environ.get(name, "0").lower() in ("1", "true", "yes")


class Config:
    def __init__(self):
        self.SECRET_KEY = _secret_key()
        self.SQLALCHEMY_DATABASE_URI = _database_url()
        if (self.SQLALCHEMY_DATABASE_URI or "").startswith("postgresql"):
            # Open a connection only while it is needed, and work with pooled hosts like Neon.
            self.SQLALCHEMY_ENGINE_OPTIONS = {
                "poolclass": NullPool,
                "connect_args": {"prepare_threshold": None},
            }
        # Settings the site can't run without. create_app() shows a setup page for these.
        self.MISSING_SETTINGS = []
        if not self.SECRET_KEY:
            self.MISSING_SETTINGS.append("SECRET_KEY")
        if not self.SQLALCHEMY_DATABASE_URI or (
            ON_VERCEL and self.SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        ):
            self.MISSING_SETTINGS.append("DATABASE_URL")
        self.APP_TIMEZONE = os.environ.get("APP_TIMEZONE") or "Asia/Phnom_Penh"
        self.BEHIND_PROXY = ON_VERCEL or _flag("BEHIND_PROXY")
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_COOKIE_SECURE = ON_VERCEL or _flag("HTTPS_ONLY")
        self.REMEMBER_COOKIE_HTTPONLY = True
        self.REMEMBER_COOKIE_SAMESITE = "Lax"
        self.REMEMBER_COOKIE_SECURE = ON_VERCEL or _flag("HTTPS_ONLY")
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
        # Set TEST_DATABASE_URL to an EMPTY Postgres database to test with Postgres.
        # The tests delete every table in it.
        test_database = os.environ.get("TEST_DATABASE_URL")
        self.SQLALCHEMY_DATABASE_URI = test_database or "sqlite:///:memory:"
        self.SQLALCHEMY_ENGINE_OPTIONS = {"poolclass": NullPool} if test_database else {}
        self.MISSING_SETTINGS = []
        self.WTF_CSRF_ENABLED = False
        self.RATELIMIT_ENABLED = False

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _as_bool(val, default=False):
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "on")


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-change-in-production")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")

    _db_url = os.getenv("DATABASE_URL", "")
    if _db_url.startswith("postgres://"):
        _db_url = _db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif _db_url.startswith("postgresql://"):
        _db_url = _db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    SQLALCHEMY_DATABASE_URI = _db_url or f"sqlite:///{BASE_DIR / 'instance' / 'codexing.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session & Cookies
    SESSION_COOKIE_NAME = "codexing_sid"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), False)
    SESSION_LIFETIME_HOURS = int(os.getenv("SESSION_LIFETIME_HOURS", "72"))
    PERMANENT_SESSION_LIFETIME = timedelta(hours=SESSION_LIFETIME_HOURS)

    # Auth & Private Access
    REQUIRE_EMAIL_VERIFICATION = _as_bool(os.getenv("REQUIRE_EMAIL_VERIFICATION"), True)
    HOST_NAME = os.getenv("HOST_NAME", "Madhav")
    HOST_EMAIL = os.getenv("HOST_EMAIL", "host@codexing.local")
    HOST_PASSWORD = os.getenv("HOST_PASSWORD", "ChangeMeHost123!")
    DEFAULT_INVITE_CODE = os.getenv("DEFAULT_INVITE_CODE", "CREW-2026")

    # Compiler / Judge0 CE
    COMPILER_PROVIDER = os.getenv("COMPILER_PROVIDER", "auto")
    JUDGE0_API_URL = os.getenv("JUDGE0_API_URL", "").rstrip("/")
    JUDGE0_API_KEY = os.getenv("JUDGE0_API_KEY", "")
    JUDGE0_AUTH_HEADER = os.getenv("JUDGE0_AUTH_HEADER", "X-Auth-Token")
    JUDGE0_RAPIDAPI_HOST = os.getenv("JUDGE0_RAPIDAPI_HOST", "judge0-ce.p.rapidapi.com")
    JUDGE0_TIMEOUT_SECONDS = int(os.getenv("JUDGE0_TIMEOUT_SECONDS", "15"))

    EXEC_DEFAULT_TIME_LIMIT = float(os.getenv("EXEC_DEFAULT_TIME_LIMIT", "2.0"))
    EXEC_DEFAULT_MEMORY_LIMIT_KB = int(os.getenv("EXEC_DEFAULT_MEMORY_LIMIT_KB", "131072"))
    EXEC_MAX_OUTPUT_CHARS = int(os.getenv("EXEC_MAX_OUTPUT_CHARS", "32768"))
    EXEC_RATE_LIMIT_PER_MIN = int(os.getenv("EXEC_RATE_LIMIT_PER_MIN", "30"))

    # Mail (HTTP APIs for Render Free Tier + SMTP for local/paid hosts)
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = _as_bool(os.getenv("MAIL_USE_TLS"), True)
    MAIL_USE_SSL = _as_bool(os.getenv("MAIL_USE_SSL"), False)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "noreply@codexing.local")
    APP_BASE_URL = (os.getenv("APP_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")

    # Aptitude AI Tutor (optional env fallback + AES-256-GCM encryption master key)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    APTITUDE_AI_MODEL = os.getenv("APTITUDE_AI_MODEL", "gemini-2.0-flash")
    AI_ENCRYPTION_KEY = os.getenv("AI_ENCRYPTION_KEY", "")
    AI_HTTP_TIMEOUT_SECONDS = max(15, min(int(os.getenv("AI_HTTP_TIMEOUT_SECONDS", "120")), 300))

    # Limiter
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    REQUIRE_EMAIL_VERIFICATION = True
    COMPILER_PROVIDER = "local_sandbox"
    SECRET_KEY = "test-secret-key"
    HOST_NAME = "Madhav"
    HOST_EMAIL = "host@codexing.local"
    HOST_PASSWORD = "ChangeMeHost123!"
    AI_ENCRYPTION_KEY = "test-ai-encryption-master-key-codexing-32b"


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), True)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}

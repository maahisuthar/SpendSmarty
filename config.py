import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))


def _normalize_database_url(url):
    """Normalize postgres:// URLs to postgresql:// for psycopg."""
    url = (url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "spendsmart-dev-secret-key-change-in-prod")
    DATABASE_URL = _normalize_database_url(
        os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
    )
    PGHOST = os.environ.get("PGHOST", "")
    PGPORT = int(os.environ.get("PGPORT", "5432"))
    PGUSER = os.environ.get("PGUSER", "postgres")
    PGPASSWORD = os.environ.get("PGPASSWORD", "")
    PGDATABASE = os.environ.get("PGDATABASE", "postgres")
    PGSSLMODE = os.environ.get("PGSSLMODE", "require")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 86400 * 7  # 7 days

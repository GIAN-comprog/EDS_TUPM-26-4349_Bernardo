"""Application configuration. Secrets come from the environment (.env), never from source."""
import os, secrets, logging
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    if not SECRET_KEY:
        # Development fallback: random per run (sessions reset on restart). Set SECRET_KEY in .env!
        SECRET_KEY = secrets.token_hex(32)
        logging.warning("SECRET_KEY not set - using a temporary random key. See README.")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(BASE_DIR / "instance" / "app.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 2       # sessions expire after 2 hours
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 60 * 60 * 2
    OUTPUT_DIR = BASE_DIR / "outputs"

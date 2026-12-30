import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-me-in-production-career-rec-2026")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Build database URI: prefers DATABASE_URL, then MYSQL_* variables, then SQLite fallback
    _is_vercel = os.environ.get("VERCEL") == "1"
    _database_url = os.environ.get("DATABASE_URL")
    if not _database_url:
        mysql_user = os.environ.get("MYSQL_USER")
        mysql_host = os.environ.get("MYSQL_HOST")
        mysql_db = os.environ.get("MYSQL_DATABASE")
        if mysql_user and mysql_host and mysql_db:
            mysql_pass = os.environ.get("MYSQL_PASSWORD", "")
            mysql_port = os.environ.get("MYSQL_PORT", "3306")
            _database_url = (
                f"mysql+pymysql://{mysql_user}:{mysql_pass}@{mysql_host}:{mysql_port}"
                f"/{mysql_db}?charset=utf8mb4"
            )
        elif _is_vercel:
            _database_url = "sqlite:////tmp/career_recommendation.db"
        else:
            _database_url = f"sqlite:///{BASE_DIR / 'career_recommendation.db'}"

    SQLALCHEMY_DATABASE_URI = _database_url
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # File upload settings (use writable /tmp on Vercel serverless)
    UPLOAD_FOLDER = (
        "/tmp/uploads"
        if _is_vercel
        else str(BASE_DIR / os.environ.get("UPLOAD_FOLDER", "uploads"))
    )
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "5")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf"}

    # Session & CSRF security
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_DURATION = timedelta(days=7)

    # ML / clustering settings
    ML_DIR = str(BASE_DIR / "ml")
    ML_ARTIFACTS_DIR = str(BASE_DIR / "ml" / "artifacts")
    REFERENCE_DATASET_PATH = str(BASE_DIR / "ml" / "reference_skill_dataset.csv")
    STATIC_CHARTS_DIR = str(BASE_DIR / "static" / "images" / "charts")
    MIN_CLUSTER_RECORDS = int(os.environ.get("MIN_CLUSTER_RECORDS", "10"))
    MIN_CANDIDATE_ASSESSED_SKILLS = int(os.environ.get("MIN_CANDIDATE_ASSESSED_SKILLS", "2"))

    # Assessment configuration (5 focused questions per skill inside one assessment)
    QUESTIONS_PER_SKILL = int(os.environ.get("QUESTIONS_PER_SKILL", "5"))

    # Optional external LLM configuration for unknown custom skills
    LLM_API_KEY = os.environ.get("LLM_API_KEY", "").strip()
    LLM_API_URL = os.environ.get("LLM_API_URL", "https://api.openai.com/v1/chat/completions").strip()
    LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini").strip()


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}

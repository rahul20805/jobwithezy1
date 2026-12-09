import os
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]
IS_VERCEL = bool(os.getenv("VERCEL"))

SEED_DB_PATH = BACKEND_DIR / "seed_data" / "jobwithezy1.db"


def _resolve_database_url() -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    if IS_VERCEL:
        tmp_db = Path("/tmp/jobwithezy1.db")
        if not tmp_db.exists() and SEED_DB_PATH.exists():
            shutil.copy2(SEED_DB_PATH, tmp_db)
        return f"sqlite:///{tmp_db.as_posix()}"
    return f"sqlite:///{(BACKEND_DIR / 'jobwithezy1.db').as_posix()}"


DATABASE_URL = _resolve_database_url()

_excel_env = os.getenv("EXCEL_PATH")
if _excel_env:
    EXCEL_PATH = Path(_excel_env)
elif (BACKEND_DIR / "international_tech_opportunities_cumulative_batch_04.xlsx").exists():
    EXCEL_PATH = BACKEND_DIR / "international_tech_opportunities_cumulative_batch_04.xlsx"
else:
    EXCEL_PATH = BASE_DIR / "international_tech_opportunities_cumulative_batch_04.xlsx"

JWT_SECRET = os.getenv("JWT_SECRET", "jobwithezy1-dev-secret-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))

default_upload = "/tmp/jobwithezy1_uploads" if IS_VERCEL else str(BACKEND_DIR / "uploads")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", default_upload))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "*",
    ).split(",")
    if origin.strip()
]

SUPPORTED_ROLES = [
    "Student",
    "Fresher",
    "Experienced professional",
    "Researcher",
    "Freelancer",
    "Career switcher",
    "Recruiter",
    "Employer",
    "Startup founder",
    "University representative",
    "Administrator",
]

KANBAN_STAGES = [
    "Discovered",
    "Saved",
    "Preparing application",
    "Applied",
    "Recruiter contacted",
    "Follow-up scheduled",
    "Assessment",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
]

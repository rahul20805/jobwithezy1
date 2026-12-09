import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'jobwithezy1.db').as_posix()}")
EXCEL_PATH = Path(
    os.getenv(
        "EXCEL_PATH",
        str(BASE_DIR / "international_tech_opportunities_cumulative_batch_04.xlsx"),
    )
)
JWT_SECRET = os.getenv("JWT_SECRET", "jobwithezy1-dev-secret-change-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BACKEND_DIR / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,https://job.ezy1.site,https://www.job.ezy1.site",
    ).split(",")
    if origin.strip()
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

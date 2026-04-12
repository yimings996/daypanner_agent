import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/callback")
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/calendar"]

DATABASE_URL = f"sqlite:///{BASE_DIR}/db/planner.db"

OSRM_BASE_URL = "http://router.project-osrm.org/route/v1"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

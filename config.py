import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-development-secret")
    DATABASE = str(BASE_DIR / "database" / "attendance.db")
    UPLOAD_FOLDER = str(BASE_DIR / "dataset")
    MODEL_FOLDER = str(BASE_DIR / "models")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

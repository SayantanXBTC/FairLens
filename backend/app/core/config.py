import logging
import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    firebase_credentials_path: str = os.getenv("FIREBASE_CREDENTIALS_PATH", "./serviceAccountKey.json")
    firebase_storage_bucket: str = os.getenv("FIREBASE_STORAGE_BUCKET", "")
    firestore_collection: str = os.getenv("FIRESTORE_COLLECTION", "audits")
    google_cloud_project: str = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "200"))
    allowed_extensions: list[str] = os.getenv("ALLOWED_EXTENSIONS", "pkl,h5,pt,pth,json,ubj,csv").split(",")
    file_auto_delete_hours: int = int(os.getenv("FILE_AUTO_DELETE_HOURS", "1"))
    cleanup_secret: str = os.getenv("CLEANUP_SECRET", "")
    cors_origin: str = os.getenv("CORS_ORIGIN", "http://localhost:5173")
    environment: str = os.getenv("ENVIRONMENT", "development")
    port: int = int(os.getenv("PORT", "8000"))


@lru_cache()
def get_settings() -> Settings:
    return Settings()

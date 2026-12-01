from pydantic_settings import BaseSettings, SettingsConfigDict
import os
import hashlib
from cryptography.fernet import Fernet

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/cashbuffer"
    TELEGRAM_BOT_TOKEN: str = ""
    ENCRYPTION_KEY: str = ""
    LOCAL_JWT_SECRET: str = ""
    ALLOWED_ORIGINS: str = ""
    KINDE_DOMAIN: str = ""
    KINDE_CLIENT_ID: str = ""
    KINDE_CLIENT_SECRET: str = ""
    KINDE_CALLBACK_URL: str = "http://localhost:8000/callback"
    KINDE_AUDIENCE: str = ""
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/ingress/gmail/callback"
    GMAIL_OAUTH_STATE_SECRET: str = ""
    WEB_BASE_URL: str = "http://localhost:3001"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

def validate_settings(settings: Settings):
    if not settings.ENCRYPTION_KEY:
        raise ValueError("ENCRYPTION_KEY must be set.")
    # Hash of compromised key: "REMOVED_KEY"
    if hashlib.sha256(settings.ENCRYPTION_KEY.encode()).hexdigest() == "REMOVED_KEY":
        raise ValueError("CRITICAL: Default compromised ENCRYPTION_KEY detected. Set a new unique key.")
    try:
        Fernet(settings.ENCRYPTION_KEY.encode())
    except Exception:
        raise ValueError("ENCRYPTION_KEY must be a valid Fernet key.")

settings = Settings()
# Don't validate here to avoid import issues in tests, only in main.py

import hashlib

from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/cashbuffer"
    TELEGRAM_BOT_TOKEN: str = ""
    # Used for encrypting BYO-LLM API keys at rest. (Requires a 32-byte url-safe base64-encoded bytes string)
    ENCRYPTION_KEY: str = ""  # required, no default: generate with Fernet.generate_key()
    # Local & MCP JWT Secret for self-hosted mode
    LOCAL_JWT_SECRET: str = ""
    # Allowed CORS Origins (comma-separated, e.g. "https://cashbuffer.example.com,http://localhost:3000")
    ALLOWED_ORIGINS: str = ""
    # Kinde Configurations
    KINDE_DOMAIN: str = ""
    KINDE_CLIENT_ID: str = ""
    KINDE_CLIENT_SECRET: str = ""
    KINDE_CALLBACK_URL: str = "http://localhost:8000/callback"
    KINDE_AUDIENCE: str = ""
    # Google OAuth Configurations
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/ingress/gmail/callback"
    GMAIL_OAUTH_STATE_SECRET: str = ""
    WEB_BASE_URL: str = "http://localhost:3001"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


# sha256 of the formerly committed default key (public in git history): never accept it again.
_COMPROMISED_KEY_SHA256 = "REMOVED_KEY"


def validate_settings(s: Settings) -> None:
    """Fail fast at startup on a missing/compromised/invalid ENCRYPTION_KEY (never prints the value)."""
    key = s.ENCRYPTION_KEY
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not set. Generate one: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"")
    if hashlib.sha256(key.encode()).hexdigest() == _COMPROMISED_KEY_SHA256:
        raise RuntimeError("ENCRYPTION_KEY is the old publicly committed default and is compromised. Set a new unique key.")
    try:
        Fernet(key.encode())
    except Exception:
        raise RuntimeError("ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes).") from None


settings = Settings()

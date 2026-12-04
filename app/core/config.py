from cryptography.fernet import Fernet
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/cashbuffer"
    TELEGRAM_BOT_TOKEN: str = ""
    # Used for encrypting BYO-LLM API keys at rest. (Requires a 32-byte url-safe base64-encoded bytes string)
    ENCRYPTION_KEY: str = ""  # required, no default: generate with Fernet.generate_key()
    AUTH_MODE: str  # kinde | local | test (required, no default)
    # Local & MCP JWT Secret for self-hosted mode
    LOCAL_JWT_SECRET: str = ""
    ALLOW_REGISTRATION: bool = False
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
    APP_ENV: str = "production"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # If local/test mode, ensure we have a secure-enough secret
    @model_validator(mode='after')
    def validate_settings(self) -> 'Settings':
        if not self.AUTH_MODE:
            raise ValueError("AUTH_MODE must be set")
        if self.AUTH_MODE not in ["kinde", "local", "test"]:
            raise ValueError("AUTH_MODE must be one of: kinde, local, test")

        if self.AUTH_MODE in ["local", "test"] and len(self.LOCAL_JWT_SECRET) < 32:
            raise ValueError("LOCAL_JWT_SECRET must be at least 32 characters for local/test mode")

        if self.AUTH_MODE == "kinde":
            if not self.KINDE_DOMAIN or not self.KINDE_AUDIENCE:
                raise ValueError("KINDE_DOMAIN and KINDE_AUDIENCE required for kinde mode")

        if self.AUTH_MODE == "test" and self.APP_ENV != "test":
            raise ValueError("test mode allowed only when APP_ENV=test")

        return self

def validate_settings(s: Settings) -> None:
    """Fail fast at startup on a missing/invalid ENCRYPTION_KEY (never prints the value)."""
    key = s.ENCRYPTION_KEY
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not set. Generate one: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"")
    try:
        Fernet(key.encode())
    except Exception:
        raise RuntimeError("ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes).") from None


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/cashbuffer"
    TELEGRAM_BOT_TOKEN: str = ""
    # Used for encrypting BYO-LLM API keys at rest. (Requires a 32-byte url-safe base64-encoded bytes string)
    ENCRYPTION_KEY: str = "REMOVED_KEY"
    AUTH_MODE: str  # kinde | local | test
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
    APP_ENV: str = "production"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def __init__(self, **data):
        super().__init__(**data)
        if not self.AUTH_MODE:
            raise ValueError("AUTH_MODE must be set")
        if self.AUTH_MODE not in ["kinde", "local", "test"]:
            raise ValueError("AUTH_MODE must be one of: kinde, local, test")
        if self.AUTH_MODE == "local":
            if not self.LOCAL_JWT_SECRET or len(self.LOCAL_JWT_SECRET) < 32:
                raise ValueError("LOCAL_JWT_SECRET must be at least 32 chars for local mode")
        if self.AUTH_MODE == "kinde":
            if not self.KINDE_DOMAIN or not self.KINDE_AUDIENCE:
                raise ValueError("KINDE_DOMAIN and KINDE_AUDIENCE required for kinde mode")
        if self.AUTH_MODE == "test" and self.APP_ENV != "test":
            raise ValueError("test mode allowed only in APP_ENV=test")


settings = Settings()

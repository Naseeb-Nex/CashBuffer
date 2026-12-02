import pytest
import secrets
import os
# from app.core.config import Settings
# from app.api.auth import get_current_user
from fastapi import HTTPException
import jwt
import time

# Set environment defaults before any app import
# os.environ.setdefault("AUTH_MODE", "test")
# os.environ.setdefault("APP_ENV", "test")
# os.environ.setdefault("LOCAL_JWT_SECRET", secrets.token_urlsafe(48))


@pytest.fixture
def test_settings():
    return Settings()

@pytest.fixture
def valid_token():
    secret = os.environ.get("LOCAL_JWT_SECRET")
    return jwt.encode({"sub": "local:user1", "exp": time.time() + 3600}, secret, algorithm="HS256")


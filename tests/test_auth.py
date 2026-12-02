import pytest
import jwt
import time
import secrets
from unittest.mock import patch
from fastapi import HTTPException
from app.api.auth import get_current_user
from app.core.config import Settings

SECRET = secrets.token_urlsafe(48)
WRONG = secrets.token_urlsafe(48)

class Credentials:
    def __init__(self, credentials):
        self.credentials = credentials

@pytest.mark.asyncio
async def test_get_current_user_valid_kinde(monkeypatch):
    from app.core.config import settings
    with patch.object(settings, "AUTH_MODE", "kinde"):
        token = jwt.encode({"sub": "kinde:123", "exp": time.time() + 3600}, "secret", algorithm="HS256")
        with pytest.raises(HTTPException) as exc:
            await get_current_user(Credentials(token))
        assert exc.value.status_code == 401
        assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_valid_local(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "AUTH_MODE", "local")
    monkeypatch.setattr(settings, "LOCAL_JWT_SECRET", SECRET)
    token = jwt.encode({"sub": "local:123", "exp": time.time() + 3600}, SECRET, algorithm="HS256")
    user_id = await get_current_user(Credentials(token))
    assert user_id == "local:123"

@pytest.mark.asyncio
async def test_get_current_user_invalid_token(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "AUTH_MODE", "local")
    monkeypatch.setattr(settings, "LOCAL_JWT_SECRET", SECRET)

    # Missing exp
    token = jwt.encode({"sub": "local:123"}, SECRET, algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_missing_credentials(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(None))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_empty_token(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(""))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_kinde_garbage(monkeypatch):
    from app.core.config import settings
    with patch.object(settings, "AUTH_MODE", "kinde"):
        with pytest.raises(HTTPException) as exc:
            await get_current_user(Credentials("garbage"))
        assert exc.value.status_code == 401
        assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_local_garbage(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "AUTH_MODE", "local")
    monkeypatch.setattr(settings, "LOCAL_JWT_SECRET", SECRET)
    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials("garbage"))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

def test_startup_validation_rules():
    # cases: missing AUTH_MODE raises, local with short secret raises, kinde without domain/audience raises, test with APP_ENV production raises, valid local (secret=SECRET) ok, valid test (APP_ENV="test", LOCAL_JWT_SECRET=SECRET) ok.
    
    # Missing AUTH_MODE
    with pytest.raises(Exception): # Catch pydantic.ValidationError
        Settings(_env_file=None)
    
    # Local with short secret
    with pytest.raises(ValueError):
        Settings(_env_file=None, AUTH_MODE="local", LOCAL_JWT_SECRET="short")
        
    # Kinde without domain/audience
    with pytest.raises(ValueError):
        Settings(_env_file=None, AUTH_MODE="kinde")
        
    # Test with APP_ENV production
    with pytest.raises(ValueError):
        Settings(_env_file=None, AUTH_MODE="test", APP_ENV="production", LOCAL_JWT_SECRET=SECRET)
        
    # Valid local
    Settings(_env_file=None, AUTH_MODE="local", LOCAL_JWT_SECRET=SECRET)
    
    # Valid test
    Settings(_env_file=None, AUTH_MODE="test", APP_ENV="test", LOCAL_JWT_SECRET=SECRET)

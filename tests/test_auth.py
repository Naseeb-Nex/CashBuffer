import pytest
import jwt
import time
from app.api.auth import get_current_user
from fastapi import HTTPException
import secrets

@pytest.mark.asyncio
async def test_get_current_user_valid_kinde(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "kinde")
    monkeypatch.setenv("KINDE_DOMAIN", "test.kinde.com")
    monkeypatch.setenv("KINDE_AUDIENCE", "test_audience")
    
    # Reload settings
    from app.core.config import settings
    settings.AUTH_MODE = "kinde"
    settings.KINDE_DOMAIN = "test.kinde.com"
    settings.KINDE_AUDIENCE = "test_audience"

    token = jwt.encode({"sub": "kinde:123", "exp": time.time() + 3600}, "secret", algorithm="HS256")

    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_valid_local(monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("LOCAL_JWT_SECRET", secret)
    
    # Reload settings
    from app.core.config import settings
    settings.AUTH_MODE = "local"
    settings.LOCAL_JWT_SECRET = secret

    token = jwt.encode({"sub": "local:123", "exp": time.time() + 3600}, secret, algorithm="HS256")

    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    user_id = await get_current_user(Credentials(token))
    assert user_id == "local:123"

@pytest.mark.asyncio
async def test_get_current_user_invalid_token(monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("LOCAL_JWT_SECRET", secret)
    
    token = jwt.encode({"sub": "local:123"}, secret, algorithm="HS256") # No exp
    
    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials
            
    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_missing_credentials():
    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(""))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unauthorized"

@pytest.mark.asyncio
async def test_get_current_user_unauthorized_when_not_in_test_mode(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "kinde")
    monkeypatch.setenv("KINDE_DOMAIN", "test.kinde.com")
    monkeypatch.setenv("KINDE_AUDIENCE", "test_audience")
    
    # Reload settings
    from app.core.config import settings
    settings.AUTH_MODE = "kinde"
    settings.KINDE_DOMAIN = "test.kinde.com"
    settings.KINDE_AUDIENCE = "test_audience"

    token = "garbage_token"

    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401

@pytest.mark.asyncio
async def test_get_current_user_invalid_alg_none_token(monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("LOCAL_JWT_SECRET", secret)
    
    # Reload settings
    from app.core.config import settings
    settings.AUTH_MODE = "local"
    settings.LOCAL_JWT_SECRET = secret

    token = jwt.encode({"sub": "local:123", "exp": time.time() + 3600}, secret, algorithm="none")

    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401

@pytest.mark.asyncio
async def test_get_current_user_missing_exp(monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("LOCAL_JWT_SECRET", secret)
    
    # Reload settings
    from app.core.config import settings
    settings.AUTH_MODE = "local"
    settings.LOCAL_JWT_SECRET = secret

    token = jwt.encode({"sub": "local:123"}, secret, algorithm="HS256")

    class Credentials:
        def __init__(self, credentials):
            self.credentials = credentials

    with pytest.raises(HTTPException) as exc:
        await get_current_user(Credentials(token))
    assert exc.value.status_code == 401

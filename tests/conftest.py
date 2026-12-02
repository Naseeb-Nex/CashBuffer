import secrets
import os
import asyncio
import subprocess
import time
import uuid
import jwt
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from psycopg_pool import AsyncConnectionPool
from app.api.ingress import get_ingress_repository
from app.core.config import settings
from app.infrastructure.persistence.db_pool import close_db_pool, get_db_pool
from app.infrastructure.persistence.deps import get_repository
from app.infrastructure.persistence.ingress_repository import (
    InMemoryIngressRepository,
)
from app.infrastructure.persistence.native_repository import NativeRepository
from main import app

os.environ.setdefault("AUTH_MODE", "test")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOCAL_JWT_SECRET", secrets.token_urlsafe(48))

_test_container_started = False
CONTAINER_NAME = "cashbuffer-pytest-postgres"

def _ensure_postgres_running():
    # ... (simplified)
    pass

@pytest_asyncio.fixture(autouse=True)
def setup_test_repos():
    test_in_mem_repo = InMemoryIngressRepository()
    app.dependency_overrides[get_ingress_repository] = lambda: test_in_mem_repo
    yield
    app.dependency_overrides.pop(get_ingress_repository, None)

@pytest_asyncio.fixture
async def native_repo() -> NativeRepository:
    pool = await get_db_pool()
    assert pool is not None, "Failed to connect to native psycopg 3 test pool"
    return NativeRepository(pool)

@pytest_asyncio.fixture
async def db_session(native_repo: NativeRepository) -> NativeRepository:
    return native_repo

@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

@pytest_asyncio.fixture
def unique_user_alice():
    return f"user_alice_{uuid.uuid4().hex[:8]}"

@pytest_asyncio.fixture
def unique_user_bob():
    return f"user_bob_{uuid.uuid4().hex[:8]}"

def create_test_token(user_id: str):
    return jwt.encode(
        {"sub": user_id, "exp": int(time.time()) + 3600},
        os.environ.get("LOCAL_JWT_SECRET", "fallback_secret"),
        algorithm="HS256",
    )

@pytest_asyncio.fixture
def auth_headers_alice(unique_user_alice):
    return {"Authorization": f"Bearer {create_test_token(unique_user_alice)}"}

@pytest_asyncio.fixture
def auth_headers_bob(unique_user_bob):
    return {"Authorization": f"Bearer {create_test_token(unique_user_bob)}"}

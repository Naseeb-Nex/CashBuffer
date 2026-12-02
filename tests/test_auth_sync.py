import time
from unittest.mock import AsyncMock, patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import AsyncClient

from app.core.config import settings
from app.infrastructure.persistence.native_repository import NativeRepository

_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_public_key = _private_key.public_key()
_jwk = jwt.algorithms.RSAAlgorithm.to_jwk(_public_key, as_dict=True)
_jwk["kid"] = "test-sync-kid"
_jwk["use"] = "sig"


def _create_kinde_token(
    sub: str = "kinde_sync_user_1",
    aud: str = "https://api.cashbuffer.local",
    iss: str = "https://test.kinde.com",
) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "exp": now + 3600,
        "iat": now - 60,
    }
    headers = {"kid": "test-sync-kid", "alg": "RS256"}
    return jwt.encode(payload, _private_key, algorithm="RS256", headers=headers)


@pytest.fixture
def mock_jwks():
    with patch("app.api.auth.get_jwks", new_callable=AsyncMock) as m:
        m.return_value = {"keys": [_jwk]}
        yield m


@pytest.mark.asyncio
async def test_sync_unauthenticated_returns_401(client: AsyncClient):
    resp = await client.post("/api/v1/auth/sync", json={"email": "anon@test.com"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_sync_creates_user_and_household(
    client: AsyncClient, auth_headers_alice, unique_user_alice, native_repo: NativeRepository
):
    resp = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": f"{unique_user_alice}@example.com"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "synchronized"
    assert data["user"]["idp_user_id"] == unique_user_alice
    assert data["user"]["email"] == f"{unique_user_alice}@example.com"
    assert data["user"]["id"] is not None

    # Verify user and household in DB
    user_id = data["user"]["id"]
    user = await native_repo.get_user_by_id(user_id)
    assert user is not None
    assert user.idp_user_id == unique_user_alice

    # Verify household
    async with native_repo.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT household_id, role FROM household_members WHERE user_id = %s;",
                (user_id,),
            )
            rows = await cur.fetchall()
            assert len(rows) == 1
            assert rows[0][1] == "owner"


@pytest.mark.asyncio
async def test_sync_idempotent(
    client: AsyncClient, auth_headers_alice, unique_user_alice, native_repo: NativeRepository
):
    # Call 1
    resp1 = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": f"{unique_user_alice}@example.com"},
    )
    assert resp1.status_code == 200
    user1 = resp1.json()["user"]

    # Call 2 with identical payload
    resp2 = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": f"{unique_user_alice}@example.com"},
    )
    assert resp2.status_code == 200
    user2 = resp2.json()["user"]

    assert user1["id"] == user2["id"]
    assert user1["email"] == user2["email"]

    # Verify household is not duplicated
    async with native_repo.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT count(*) FROM household_members WHERE user_id = %s;",
                (user1["id"],),
            )
            count = (await cur.fetchone())[0]
            assert count == 1


@pytest.mark.asyncio
async def test_sync_email_update(
    client: AsyncClient, auth_headers_alice, unique_user_alice
):
    # Call 1: initial email
    resp1 = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": f"{unique_user_alice}@example.com"},
    )
    assert resp1.status_code == 200

    # Call 2: updated email
    updated_email = f"{unique_user_alice}_updated@example.com"
    resp2 = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": updated_email},
    )
    assert resp2.status_code == 200
    data = resp2.json()
    assert data["user"]["email"] == updated_email
    assert data["user"]["id"] == resp1.json()["user"]["id"]


@pytest.mark.asyncio
async def test_sync_cross_user_isolation_rejects_spoofed_idp_user_id(
    client: AsyncClient, auth_headers_alice, unique_user_alice, unique_user_bob
):
    # Alice attempts to specify Bob's idp_user_id in payload
    resp = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"idp_user_id": unique_user_bob, "email": "spoof@example.com"},
    )
    assert resp.status_code == 403
    assert "Cannot sync profile for a different identity" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_sync_cross_user_isolation_rejects_email_collision(
    client: AsyncClient,
    auth_headers_alice,
    auth_headers_bob,
    unique_user_alice,
    unique_user_bob,
):
    shared_email = f"shared_{unique_user_alice}@example.com"

    # Alice creates account with shared_email
    resp_alice = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": shared_email},
    )
    assert resp_alice.status_code == 200

    # Bob attempts to sync using Alice's existing email
    resp_bob = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_bob,
        json={"email": shared_email},
    )
    assert resp_bob.status_code == 409
    assert "Email is already associated with another account" in resp_bob.json()["detail"]


@pytest.mark.asyncio
async def test_sync_cross_user_household_isolation(
    client: AsyncClient,
    auth_headers_alice,
    auth_headers_bob,
    unique_user_alice,
    unique_user_bob,
    native_repo: NativeRepository,
):
    # Alice syncs
    resp_alice = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_alice,
        json={"email": f"{unique_user_alice}@example.com"},
    )
    assert resp_alice.status_code == 200
    alice_id = resp_alice.json()["user"]["id"]

    # Bob syncs
    resp_bob = await client.post(
        "/api/v1/auth/sync",
        headers=auth_headers_bob,
        json={"email": f"{unique_user_bob}@example.com"},
    )
    assert resp_bob.status_code == 200
    bob_id = resp_bob.json()["user"]["id"]

    assert alice_id != bob_id

    # Verify each has a different household
    async with native_repo.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT household_id FROM household_members WHERE user_id = %s;",
                (alice_id,),
            )
            alice_hh = (await cur.fetchone())[0]

            await cur.execute(
                "SELECT household_id FROM household_members WHERE user_id = %s;",
                (bob_id,),
            )
            bob_hh = (await cur.fetchone())[0]

            assert alice_hh != bob_hh


@pytest.mark.asyncio
async def test_sync_with_kinde_access_token_audience(client: AsyncClient, mock_jwks):
    kinde_sub = "kinde_real_test_sub_999"
    token = _create_kinde_token(
        sub=kinde_sub,
        aud="https://api.cashbuffer.local",
        iss="https://test.kinde.com",
    )
    headers = {"Authorization": f"Bearer {token}"}

    with patch.object(settings, "KINDE_DOMAIN", "https://test.kinde.com"), patch.object(
        settings, "KINDE_AUDIENCE", "https://api.cashbuffer.local"
    ), patch.object(settings, "AUTH_MODE", "kinde"):
        resp = await client.post(
            "/api/v1/auth/sync",
            headers=headers,
            json={"email": "kinde_synced@example.com"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["user"]["idp_user_id"] == kinde_sub
        assert data["user"]["email"] == "kinde_synced@example.com"

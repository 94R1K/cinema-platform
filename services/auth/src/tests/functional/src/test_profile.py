from uuid import uuid4

import pytest

from tests.core.config import settings


pytestmark = pytest.mark.asyncio(loop_scope="session")
USERS_URL = f"{settings.service_url}/internal/v1/users"


@pytest.fixture
def internal_headers():
    return {"X-Internal-API-Key": settings.internal_api_key.get_secret_value()}


async def test_profile_only_returns_name(client_session, create_user, internal_headers):
    user = await create_user(is_superuser=True)
    response = await client_session.get(
        f"{USERS_URL}/{user['id']}/profile", headers=internal_headers
    )
    assert response.status_code == 200
    assert response.json() == {"first_name": "Test", "last_name": "User"}


@pytest.mark.parametrize("headers", [{}, {"X-Internal-API-Key": "wrong"}])
async def test_profile_requires_internal_key(client_session, headers):
    response = await client_session.get(
        f"{USERS_URL}/{uuid4()}/profile", headers=headers
    )
    assert response.status_code == 403


async def test_profile_unknown_user(client_session, internal_headers):
    response = await client_session.get(
        f"{USERS_URL}/{uuid4()}/profile", headers=internal_headers
    )
    assert response.status_code == 404


async def test_profile_inactive_user(client_session, create_user, internal_headers):
    user = await create_user(is_active=False)
    response = await client_session.get(
        f"{USERS_URL}/{user['id']}/profile", headers=internal_headers
    )
    assert response.status_code == 401


async def test_profile_invalid_uuid(client_session, internal_headers):
    response = await client_session.get(
        f"{USERS_URL}/invalid/profile", headers=internal_headers
    )
    assert response.status_code == 422

"""Root pytest configuration and shared fixtures."""
import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def auth_client(api_client, user_factory):
    """Authenticated APIClient for a default customer user."""
    from rest_framework_simplejwt.tokens import RefreshToken

    user = user_factory()
    refresh = RefreshToken.for_user(user)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    api_client._user = user
    return api_client


@pytest.fixture
def admin_client(api_client, user_factory):
    from rest_framework_simplejwt.tokens import RefreshToken

    user = user_factory(role="admin", is_staff=True)
    refresh = RefreshToken.for_user(user)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    api_client._user = user
    return api_client


@pytest.fixture
def caretaker_client(api_client, user_factory):
    from rest_framework_simplejwt.tokens import RefreshToken

    user = user_factory(role="caretaker")
    refresh = RefreshToken.for_user(user)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    api_client._user = user
    return api_client


@pytest.fixture
def user_factory(db):
    from accounts.tests.factories import UserFactory

    return UserFactory

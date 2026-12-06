"""Exercise the actual application boundary with a synthetic Supabase transport."""

import json
from collections.abc import Iterator
from email.message import Message
from typing import Any
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest
from fastapi.testclient import TestClient

from app.errors import AppError
from app.identity import (
    AuthSettings,
    SupabaseIdentity,
    get_identity_provider,
    require_authentication,
    require_demo_user,
)
from app.main import app
from app.rev.fixtures import review_package
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository


@pytest.fixture
def auth(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, SupabaseIdentity, list[str]]]:
    """Exercise the real authentication dependencies with a simulated identity provider."""
    app.dependency_overrides.pop(require_authentication, None)
    app.dependency_overrides.pop(require_demo_user, None)
    provider = SupabaseIdentity(
        AuthSettings(
            "https://synthetic.example.invalid",
            "sb_publishable_synthetic",
            "shared-user",
        )
    )
    paths: list[str] = []

    def call(
        method: str,
        path: str,
        body: dict[str, str] | None = None,
        token: str | None = None,
    ) -> dict[str, Any]:
        """Return synthetic Supabase responses and record provider requests."""
        paths.append(path)
        if path == "/user":
            if token == "other-token":
                return {"id": "other-user"}
            if token != "shared-token":
                raise AppError(
                    401, "AUTH_REJECTED", "The authentication request was not accepted."
                )
            return {"id": "shared-user"}
        if path.startswith("/token"):
            if body is None or body["password"] != "synthetic-password":
                raise AppError(
                    401, "AUTH_REJECTED", "The authentication request was not accepted."
                )
            return {"access_token": "shared-token", "refresh_token": "must-not-leak"}
        return {}

    monkeypatch.setattr(provider, "call", call)
    app.dependency_overrides[get_identity_provider] = lambda: provider
    yield TestClient(app), provider, paths
    app.dependency_overrides.pop(get_identity_provider, None)
    app.dependency_overrides.pop(get_repository, None)


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/v1/jira-tickets"),
        ("GET", "/api/v1/review-packages/rev-0001"),
        ("POST", "/api/v1/review-packages"),
        ("POST", "/api/v1/review-packages/rev-0001/assembly"),
        ("POST", "/api/v1/review-packages/rev-0001/export"),
        (
            "GET",
            "/api/v1/review-packages/rev-0001/export/files/checklist.xlsx?revision=1",
        ),
        ("GET", "/api/v1/review-packages/rev-0001/review-sections"),
        ("GET", "/api/v1/review-packages/rev-0001/review-sections/alpha"),
        ("PUT", "/api/v1/review-packages/rev-0001/review-sections/alpha/assessment"),
        ("GET", "/api/v1/review-packages/rev-0001/findings"),
        ("POST", "/api/v1/review-packages/rev-0001/findings"),
        ("PATCH", "/api/v1/review-packages/rev-0001/findings/F-1"),
        ("PUT", "/api/v1/review-packages/rev-0001/findings/F-1/author-response"),
        ("POST", "/api/v1/review-packages/rev-0001/closure"),
        ("GET", "/api/v1/review-packages/rev-0001/closure"),
        ("GET", "/api/v1/metrics"),
    ],
)
def test_every_api_area_refuses_anonymous_requests(auth: Any, method: str, path: str):
    """Verify that every API area refuses anonymous requests."""
    client, _, paths = auth
    response = client.request(
        method, path, json={} if method in ("POST", "PUT", "PATCH") else None
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"
    assert paths == []


@pytest.mark.parametrize(
    "token,status",
    [("expired-token", 401), ("other-token", 403), ("shared-token", 200)],
)
def test_only_the_verified_shared_account_can_read_the_demo(
    auth: Any, token: str, status: int
):
    """Verify that only the verified shared account can read the demo."""
    client, _, paths = auth
    response = client.get(
        "/api/v1/jira-tickets", headers={"Authorization": "Bearer " + token}
    )
    assert response.status_code == status
    assert "/user" in paths


def test_sign_in_returns_only_the_approved_session(auth: Any):
    """Verify that sign-in returns only the approved session."""
    client, _, _ = auth
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"email": "synthetic@example.invalid", "password": "synthetic-password"},
    )
    assert response.status_code == 200
    assert response.json()["data"] == {
        "access_token": "shared-token",
        "user_id": "shared-user",
    }
    assert response.headers["cache-control"] == "no-store"
    assert "refresh_token" not in response.text


def test_logout_calls_the_provider(auth: Any):
    """Verify that logout calls the provider."""
    client, _, paths = auth
    response = client.post(
        "/api/v1/auth/sign-out", headers={"Authorization": "Bearer shared-token"}
    )
    assert response.status_code == 200
    assert "/logout" in paths


def test_created_package_and_audit_use_the_verified_identity(auth: Any):
    """Verify that created package and audit use the verified identity."""
    client, _, _ = auth
    repository = ReviewPackageRepository()
    app.dependency_overrides[get_repository] = lambda: repository
    response = client.post(
        "/api/v1/review-packages",
        headers={"Authorization": "Bearer shared-token"},
        json={"project_ticket": "TKT-1001", "platforms": ["shared", "alpha"]},
    )
    assert response.status_code == 201
    assert response.json()["data"]["author_identity"] == "shared-user"
    assert repository.audit_events()[0].actor_identity == "shared-user"


def test_sign_in_does_not_return_a_session_to_another_user(
    auth: Any, monkeypatch: pytest.MonkeyPatch
):
    """Verify that sign-in does not return a session to another user."""
    client, provider, _ = auth

    def other_user(
        method: str, path: str, body: Any = None, token: Any = None
    ) -> dict[str, Any]:
        """Simulate a provider session for a user outside the shared demo."""
        if path == "/user":
            return {"id": "other-user"}
        return {"access_token": "other-token"}

    monkeypatch.setattr(provider, "call", other_user)
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"email": "other@example.invalid", "password": "synthetic-password"},
    )
    assert response.status_code == 403
    assert "access_token" not in response.text


def test_health_is_public(auth: Any):
    """Verify that the health endpoint is public."""
    client, _, paths = auth
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert paths == []


def test_provider_outage_does_not_grant_access(
    auth: Any, monkeypatch: pytest.MonkeyPatch
):
    """Verify that a provider outage does not grant access."""
    client, provider, _ = auth

    def unavailable(*args: Any, **kwargs: Any) -> dict[str, Any]:
        """Simulate an identity provider outage."""
        raise AppError(503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable.")

    monkeypatch.setattr(provider, "call", unavailable)
    response = client.get(
        "/api/v1/jira-tickets", headers={"Authorization": "Bearer shared-token"}
    )
    assert response.status_code == 503


def test_foreign_review_cannot_be_read_or_exported(auth: Any):
    """Verify that another user’s review cannot be read or exported."""
    client, _, _ = auth
    repository = ReviewPackageRepository()
    package = review_package().model_copy(update={"author_identity": "another-author"})
    repository.save(package)
    app.dependency_overrides[get_repository] = lambda: repository
    for method, suffix in [
        ("GET", ""),
        ("POST", "/assembly"),
        ("POST", "/export"),
        ("GET", "/export/files/checklist.xlsx?revision=1"),
        ("GET", "/review-sections"),
        ("GET", "/review-sections/alpha"),
        ("PUT", "/review-sections/alpha/assessment"),
        ("GET", "/findings"),
        ("POST", "/findings"),
        ("PATCH", "/findings/F-1"),
        ("PUT", "/findings/F-1/author-response"),
        ("POST", "/closure"),
        ("GET", "/closure"),
    ]:
        response = client.request(
            method,
            "/api/v1/review-packages/rev-0001" + suffix,
            headers={"Authorization": "Bearer shared-token"},
            json={} if method in ("POST", "PUT", "PATCH") else None,
        )
        assert response.status_code == 403


def test_transport_verifies_with_user_endpoint_and_does_not_decode_locally():
    """Verify that transport verifies with user endpoint and does not decode locally."""
    provider = SupabaseIdentity(
        AuthSettings(
            "https://synthetic.example.invalid",
            "sb_publishable_synthetic",
            "shared-user",
        )
    )
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value.read.return_value = json.dumps(
        {"id": "shared-user"}
    ).encode()
    with patch("app.identity.build_opener", return_value=opener):
        assert provider.authorize("signed-token").user_id == "shared-user"
    request = opener.open.call_args.args[0]
    assert request.full_url.endswith("/auth/v1/user")
    assert request.get_header("Authorization") == "Bearer signed-token"


@pytest.mark.parametrize(
    "failure,expected",
    [
        (URLError("secret network detail"), 503),
        (
            HTTPError(
                "https://synthetic.example.invalid", 429, "secret", Message(), None
            ),
            429,
        ),
        (
            HTTPError(
                "https://synthetic.example.invalid", 401, "secret", Message(), None
            ),
            401,
        ),
    ],
)
def test_transport_errors_are_safe(failure: Exception, expected: int):
    """Verify that transport errors are safe."""
    provider = SupabaseIdentity(
        AuthSettings(
            "https://synthetic.example.invalid",
            "sb_publishable_synthetic",
            "shared-user",
        )
    )
    with patch("app.identity.build_opener") as opener:
        opener.return_value.open.side_effect = failure
        with pytest.raises(AppError) as error:
            provider.authorize("synthetic-token")
    assert error.value.status_code == expected
    assert "secret" not in error.value.message


def test_missing_config_is_rejected(monkeypatch: pytest.MonkeyPatch):
    """Verify that missing config is rejected."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    with pytest.raises(ValueError, match="Configure"):
        AuthSettings.from_environment()


@pytest.mark.parametrize("raw", [b"[]", b"not json", b'{"unexpected": true}'])
def test_malformed_provider_responses_never_grant_access(raw: bytes):
    """Verify that malformed provider responses never grant access."""
    provider = SupabaseIdentity(
        AuthSettings(
            "https://synthetic.example.invalid",
            "sb_publishable_synthetic",
            "shared-user",
        )
    )
    with patch("app.identity.build_opener") as opener:
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = raw
        with pytest.raises(AppError) as error:
            provider.authorize("synthetic-token")
    assert error.value.status_code == 503


def test_secret_api_key_is_rejected(monkeypatch: pytest.MonkeyPatch):
    """Verify that secret API key is rejected."""
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_secret_never-use-in-this-app")
    with pytest.raises(ValueError, match="publishable"):
        AuthSettings.from_environment()

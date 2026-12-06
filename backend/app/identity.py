"""Supabase identity boundary for the shared-account Synthetic Data demo."""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import Depends
from fastapi import Request as WebRequest

from app.errors import AppError


@dataclass(frozen=True)
class Identity:
    """Carry the verified user identifier across the Application boundary."""

    user_id: str


@dataclass(frozen=True)
class AuthSettings:
    """Configure the Supabase project origin, public key, and permitted demo user."""

    url: str
    publishable_key: str
    demo_user_id: str

    @classmethod
    def from_environment(cls) -> "AuthSettings":
        """Validate the required provider configuration for shared-account sign-in."""
        names = ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "REVVIEW_DEMO_USER_ID")
        values = [os.environ.get(name, "").strip() for name in names]
        if not all(values):
            raise ValueError(
                "Configure SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and REVVIEW_DEMO_USER_ID."
            )
        url, key, user_id = values
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise ValueError("SUPABASE_URL must be an HTTPS project origin.")
        if not key.startswith("sb_publishable_"):
            raise ValueError(
                "Use a Supabase publishable key, never a secret or service-role key."
            )
        return cls(url.rstrip("/"), key, user_id)


class NoRedirect(HTTPRedirectHandler):
    """Keep credentials and bearer tokens on the configured provider origin."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        """Decline redirects so passwords and tokens stay on the provider origin."""


class SupabaseIdentity:
    """Verify the demo account through the Supabase authentication API."""

    def __init__(self, settings: AuthSettings) -> None:
        """Use the validated settings for provider requests."""
        self.settings = settings

    def call(
        self,
        method: str,
        path: str,
        body: dict[str, str] | None = None,
        token: str | None = None,
    ) -> dict[str, Any]:
        """Send an authentication request and translate provider failures to safe API
        errors.
        """
        headers = {
            "apikey": self.settings.publishable_key,
            "Accept": "application/json",
        }
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode()
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.settings.url + "/auth/v1" + path,
            data=payload,
            headers=headers,
            method=method,
        )
        try:
            with build_opener(NoRedirect()).open(request, timeout=10) as response:
                raw = response.read()
            data = json.loads(raw) if raw else {}
            if not isinstance(data, dict):
                raise TypeError("Invalid provider response")
            return data
        except HTTPError as error:
            if error.code == 429:
                raise AppError(
                    429, "AUTH_RATE_LIMITED", "Too many attempts. Try again later."
                ) from None
            if error.code in (400, 401, 403, 422):
                raise AppError(
                    401, "AUTH_REJECTED", "The authentication request was not accepted."
                ) from None
            raise AppError(
                503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable."
            ) from None
        except (URLError, TimeoutError, OSError, ValueError, TypeError):
            raise AppError(
                503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable."
            ) from None

    def authorize(self, token: str) -> Identity:
        """Verify a token with Supabase and require the configured demo account."""
        # Provider verifies the token; decoding a JWT alone never grants access.
        user = self.call("GET", "/user", token=token)
        user_id = user.get("id")
        if not isinstance(user_id, str) or not user_id:
            raise AppError(
                503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable."
            )
        if user_id != self.settings.demo_user_id:
            raise AppError(
                403,
                "DEMO_ACCESS_DENIED",
                "Only the shared test account can access this demo.",
            )
        return Identity(user_id)


@lru_cache
def get_identity_provider() -> SupabaseIdentity:
    """Return the cached identity provider initialized from validated settings."""
    return SupabaseIdentity(AuthSettings.from_environment())


def bearer_token(request: WebRequest) -> str:
    """Extract the request's bearer token or require sign-in."""
    parts = request.headers.get("authorization", "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AppError(401, "AUTH_REQUIRED", "Sign in to continue.")
    return parts[1]


def require_demo_user(
    request: WebRequest,
    provider: Annotated[SupabaseIdentity, Depends(get_identity_provider)],
) -> Identity:
    """Resolve the verified principal for a route that needs its identity."""
    return provider.authorize(bearer_token(request))


def require_authentication(
    request: WebRequest,
    provider: Annotated[SupabaseIdentity, Depends(get_identity_provider)],
) -> None:
    """Require the shared account outside the health and sign-in endpoints."""
    public = {"/api/v1/health", "/api/v1/auth/sign-in"}
    if request.url.path not in public:
        provider.authorize(bearer_token(request))

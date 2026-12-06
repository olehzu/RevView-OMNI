"""Exchange demo credentials at sign-in and end the session at sign-out."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.errors import AppError
from app.identity import SupabaseIdentity, bearer_token, get_identity_provider

router = APIRouter(prefix="/api/v1/auth")
Provider = Annotated[SupabaseIdentity, Depends(get_identity_provider)]


class Credentials(BaseModel):
    """Accept the required email and password for demo sign-in."""

    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1)
    password: str = Field(min_length=1)


@router.post("/sign-in")
def sign_in(
    body: Credentials, provider: Provider, response: Response
) -> dict[str, Any]:
    """Exchange credentials for an access token and verify the shared demo identity."""
    result = provider.call(
        "POST",
        "/token?grant_type=password",
        {"email": body.email.strip(), "password": body.password},
    )
    token = result.get("access_token")
    if not isinstance(token, str) or not token:
        raise AppError(503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable.")
    principal = provider.authorize(token)
    response.headers["Cache-Control"] = "no-store"
    # No refresh token is sent or stored. Reload/expiry requires a new sign-in.
    return {"data": {"access_token": token, "user_id": principal.user_id}}


@router.post("/sign-out")
def sign_out(
    request: Request, provider: Provider, response: Response
) -> dict[str, Any]:
    """Ask the provider to end the session identified by the request's bearer token."""
    provider.call("POST", "/logout", token=bearer_token(request))
    response.headers["Cache-Control"] = "no-store"
    return {"data": {"signed_out": True}}

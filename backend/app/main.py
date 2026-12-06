"""Compose the API with authentication, error handling, and observability."""

from fastapi import Depends, FastAPI

from app.ass.router import router as assessment_router
from app.auth_router import router as auth_router
from app.cls.router import router as export_router
from app.errors import register_error_handlers
from app.identity import get_identity_provider, require_authentication
from app.observability import configure_logging, register_observability
from app.rev.router import require_review_access, ticket_router
from app.rev.router import router as review_package_router

configure_logging()

# Required auth settings are validated at startup; no anonymous fallback.
get_identity_provider()
app = FastAPI(
    title="RevView/OMNI",
    dependencies=[Depends(require_authentication)],
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
register_error_handlers(app)
register_observability(app)
app.include_router(review_package_router, dependencies=[Depends(require_review_access)])
app.include_router(ticket_router)
app.include_router(export_router, dependencies=[Depends(require_review_access)])
app.include_router(assessment_router, dependencies=[Depends(require_review_access)])
app.include_router(auth_router)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    """Report that the application is running."""
    return {"status": "ok"}

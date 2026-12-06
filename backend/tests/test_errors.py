"""The section 8.2.3 error envelope, translated once at the trust boundary (section 8.2.1)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import AppError, register_error_handlers
from app.integration.common import IntegrationRefused, IntegrationUnavailable


def _app() -> FastAPI:
    """Create a minimal API with routes that trigger each error boundary."""
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/app-error")
    def app_error() -> None:
        """Raise a domain error with an explicit status and code."""
        raise AppError(409, "SOME_CONFLICT", "A safe message.")

    @app.get("/svn-down")
    def svn_down() -> None:
        """Simulate an unavailable SVN integration."""
        raise IntegrationUnavailable("SVN")

    @app.get("/svn-refused")
    def svn_refused() -> None:
        """Simulate an SVN commit refusal."""
        raise IntegrationRefused("SVN")

    @app.get("/jenkins-down")
    def jenkins_down() -> None:
        """Simulate an unavailable Jenkins integration."""
        raise IntegrationUnavailable("Jenkins")

    @app.get("/items/{number}")
    def item(number: int) -> dict[str, int]:
        """Accept an integer input so invalid request data exercises validation."""
        return {"number": number}

    @app.get("/crash")
    def crash() -> None:
        """Simulate an unexpected internal failure with private details."""
        raise RuntimeError("secret detail: password=hunter2")

    return app


client = TestClient(_app(), raise_server_exceptions=False)


def test_app_error_keeps_its_status_and_code_with_no_source():
    """Verify that an Application error retains its status and code with no source."""
    response = client.get("/app-error")

    assert response.status_code == 409
    assert response.json() == {
        "error": {"code": "SOME_CONFLICT", "message": "A safe message.", "source": None}
    }


def test_svn_unavailable_is_503_naming_svn():
    """Return HTTP 503 with SVN identified as the unavailable source."""
    response = client.get("/svn-down")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "SVN_UNAVAILABLE"
    assert error["source"] == "SVN"


def test_svn_refused_is_502_commit_failed_naming_svn():
    """design/cls.md 4a1: a refusal is not reported as unavailable."""
    response = client.get("/svn-refused")

    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "SVN_COMMIT_FAILED"
    assert error["source"] == "SVN"


def test_jenkins_unavailable_is_503_naming_jenkins():
    """Return HTTP 503 with Jenkins identified as the unavailable source."""
    response = client.get("/jenkins-down")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "JENKINS_UNAVAILABLE"
    assert error["source"] == "Jenkins"


def test_invalid_request_is_validation_failed():
    """Return the stable validation error for invalid request data."""
    response = client.get("/items/not-a-number")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"
    assert response.json()["error"]["source"] is None


def test_unknown_route_is_not_found_in_the_envelope():
    """Verify that unknown route is not found in the envelope."""
    response = client.get("/no-such-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_method_not_allowed_keeps_its_allow_header():
    """Verify that HTTP 405 retains its Allow header."""
    response = client.post("/app-error")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert response.headers["allow"] == "GET"


def test_unexpected_error_is_internal_error_and_leaks_no_detail():
    """Return the generic internal error without exposing exception details."""
    response = client.get("/crash")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in response.text
    assert "RuntimeError" not in response.text

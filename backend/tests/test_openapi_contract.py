"""Integrated OpenAPI surface contract."""

from fastapi import FastAPI


def test_openapi_exposes_foundation_routes_and_oauth2_scheme(app: FastAPI) -> None:
    schema = app.openapi()
    paths = set(schema["paths"])

    assert {
        "/api/v1/health",
        "/api/v1/health/ready",
        "/api/v1/auth/token",
        "/api/v1/auth/session",
        "/api/v1/users",
        "/api/v1/projects",
        "/api/v1/conversations",
        "/api/v1/tasks",
        "/api/v1/roles",
        "/api/v1/permissions",
        "/api/v1/execution/plans",
        "/api/v1/execution/jobs",
        "/api/v1/execution/history",
        "/api/v1/execution/capabilities",
        "/api/v1/execution/stop-all",
    } <= paths

    security_schemes = schema["components"]["securitySchemes"]
    oauth2_scheme = security_schemes["OAuth2PasswordBearer"]
    assert oauth2_scheme["type"] == "oauth2"
    assert oauth2_scheme["flows"]["password"]["tokenUrl"] == "/api/v1/auth/token"

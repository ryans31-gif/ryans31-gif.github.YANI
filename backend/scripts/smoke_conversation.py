"""Exercise a live Yani API and PostgreSQL database using temporary records."""

import asyncio
from datetime import timedelta
from uuid import uuid4

import httpx

from yani_backend.application.security import AuthPrincipal
from yani_backend.infrastructure.config import Settings
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import Project, User
from yani_backend.infrastructure.security.jwt import PyJWTAccessTokenService


async def seed(settings: Settings) -> tuple[str, str]:
    database = Database(settings.database_url)
    user = User(
        id=uuid4(),
        email=f"smoke-{uuid4()}@example.test",
        display_name="Smoke Test",
    )
    project = Project(
        owner_id=user.id,
        name="Milestone 3 smoke test",
        description="Temporary project for live API validation",
        requirements="Use the mock provider",
        decisions="No external AI calls",
        technology_stack=["Python", "FastAPI", "PostgreSQL"],
    )
    try:
        async with database.session() as session:
            session.add_all((user, project))
            await session.commit()
    finally:
        await database.dispose()
    token_service = PyJWTAccessTokenService(
        secret_key=settings.jwt_secret_key.get_secret_value(),
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        access_token_ttl=timedelta(minutes=settings.jwt_access_token_minutes),
    )
    token = token_service.issue_access_token(AuthPrincipal(subject=str(user.id)))
    return str(project.id), token


def main() -> None:
    settings = Settings()
    project_id, token = asyncio.run(seed(settings))
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(base_url="http://127.0.0.1:58000", timeout=15) as client:
        health = client.get("/api/v1/health")
        health.raise_for_status()
        conversation = client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"project_id": project_id, "title": "Live smoke conversation"},
        )
        conversation.raise_for_status()
        chat = client.post(
            "/api/v1/chat",
            headers=headers,
            json={
                "conversation_id": conversation.json()["id"],
                "content": "Explain why database indexes improve selected queries",
            },
        )
        chat.raise_for_status()
    body = chat.json()
    print(f"health={health.status_code}")
    print(f"conversation={conversation.status_code}")
    print(f"chat={chat.status_code} provider={body['provider']} status={body['status']}")


if __name__ == "__main__":
    main()

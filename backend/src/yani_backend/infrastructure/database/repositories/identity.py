"""SQLAlchemy identity persistence adapter."""

from sqlalchemy import select

from yani_backend.application.services.identity_service import IdentityRecord
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import User


def _record(model: User) -> IdentityRecord:
    return IdentityRecord(
        id=model.id,
        email=model.email,
        display_name=model.display_name,
        password_hash=model.password_hash,
        is_active=model.is_active,
    )


class SQLAlchemyIdentityRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def get_by_email(self, email: str) -> IdentityRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(select(User).where(User.email == email).limit(1))
        return _record(model) if model is not None else None

    async def create_user(
        self,
        *,
        email: str,
        display_name: str | None,
        password_hash: str,
    ) -> IdentityRecord:
        model = User(
            email=email,
            display_name=display_name,
            password_hash=password_hash,
            is_active=True,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
        return _record(model)

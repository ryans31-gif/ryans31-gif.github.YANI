"""SQLite lifecycle integration for the core-controlled plugin manager."""

from uuid import uuid4

import pytest

from yani_backend.application.plugins.exceptions import PluginStateError
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import PluginInstallRequest
from yani_backend.infrastructure.database import Base, Database
from yani_backend.infrastructure.database.models import User
from yani_backend.infrastructure.database.repositories.plugins import SQLAlchemyPluginRepository


def plugin_manifest(plugin_id: str = "com.example.lifecycle") -> dict[str, object]:
    return {
        "manifest_version": "1.0",
        "plugin_id": plugin_id,
        "name": "Lifecycle plugin",
        "version": "1.0.0",
        "description": "A safe lifecycle test plugin",
        "publisher": "Yani tests",
        "license": "MIT",
        "entrypoint": "plugin.json",
        "runtime": "declarative",
        "capabilities": ["test.lifecycle"],
        "permissions": [{"name": "memory.search_project", "required": False}],
        "contributions": {"prompts": {"test": "safe"}},
    }


@pytest.mark.asyncio
async def test_plugin_install_disable_uninstall_and_quarantine_are_scoped() -> None:
    database = Database("sqlite+aiosqlite:///:memory:")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    first, second = uuid4(), uuid4()
    async with database.session() as session:
        session.add_all(
            [
                User(id=first, email="plugin-one@example.test", display_name="One"),
                User(id=second, email="plugin-two@example.test", display_name="Two"),
            ]
        )
        await session.commit()
    manager = PluginManager(SQLAlchemyPluginRepository(database))
    request = PluginInstallRequest(
        manifest=plugin_manifest(), approved=True, decisions={"memory.search_project": "deny"}
    )
    installed = await manager.install(first, request)
    assert installed.status.value == "enabled"
    assert len(await manager.list(first)) == 1
    assert await manager.list(second) == ()
    updated_manifest = plugin_manifest()
    updated_manifest["version"] = "2.0.0"
    updated = await manager.update(
        "com.example.lifecycle",
        first,
        PluginInstallRequest(
            manifest=updated_manifest,
            approved=True,
            decisions={"memory.search_project": "deny"},
        ),
    )
    assert updated.status.value == "enabled"
    assert (await manager.list(first))[0].version == "2.0.0"
    rolled_back = await manager.rollback("com.example.lifecycle", first)
    assert rolled_back.version == "1.0.0"
    disabled = await manager.set_enabled("com.example.lifecycle", first, False)
    assert not disabled.enabled
    await manager.set_enabled("com.example.lifecycle", first, True)
    await manager.record_failure("com.example.lifecycle", first, "test failure")
    await manager.record_failure("com.example.lifecycle", first, "test failure")
    await manager.record_failure("com.example.lifecycle", first, "test failure")
    assert (await manager.list(first))[0].status.value == "quarantined"
    with pytest.raises(PluginStateError):
        await manager.set_enabled("com.example.lifecycle", first, True)
    await manager.uninstall("com.example.lifecycle", first)
    assert (await manager.list(first))[0].status.value == "removed"
    await database.dispose()

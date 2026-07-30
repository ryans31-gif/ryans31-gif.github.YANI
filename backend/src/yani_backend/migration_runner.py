"""Approval-gated production migration entry point.

Application replicas never run this module.  The deployment job invokes it once
after an operator has reviewed the migration plan and verified the backup.
"""

from __future__ import annotations

import os
import subprocess
import sys

from yani_backend.infrastructure.config import get_settings


def main() -> int:
    settings = get_settings()
    approved = os.getenv("YANI_MIGRATION_APPROVED", "").lower() == "true"
    if settings.app_env == "production" and not approved:
        print(
            "production migrations require YANI_MIGRATION_APPROVED=true "
            "from an approved deployment plan",
            file=sys.stderr,
        )
        return 2
    result = subprocess.run(["alembic", "upgrade", "head"], check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

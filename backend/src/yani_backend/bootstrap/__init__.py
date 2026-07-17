"""Application composition root.

This package is the only place where concrete infrastructure adapters are wired to
application services and presentation adapters.
"""

from yani_backend.bootstrap.application import create_app

__all__ = ["create_app"]

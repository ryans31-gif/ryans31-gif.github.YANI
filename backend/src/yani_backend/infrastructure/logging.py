"""Application logging configuration."""

import logging


def configure_logging(level: str) -> None:
    """Configure a predictable baseline log format for local and container execution."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

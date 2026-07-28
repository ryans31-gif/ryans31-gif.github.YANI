"""Structured application logging with request correlation."""

import json
import logging
from datetime import UTC, datetime

from yani_backend.application.context import get_request_id


class RequestContextFilter(logging.Filter):
    """Attach the current request identifier to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.__dict__["request_id"] = get_request_id() or "-"
        return True


class JsonFormatter(logging.Formatter):
    """Render one stable JSON object per log event."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": record.__dict__.get("request_id", "-"),
        }
        if record.exc_info is not None:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(level: str, *, format_name: str = "text") -> None:
    """Configure root logging for local text or machine-readable JSON output."""
    handler = logging.StreamHandler()
    handler.addFilter(RequestContextFilter())
    if format_name == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"
            )
        )

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    logging.captureWarnings(True)

"""Tests for structured logging primitives."""

import json
import logging

from yani_backend.application.context import reset_request_id, set_request_id
from yani_backend.infrastructure.logging import JsonFormatter, RequestContextFilter


def test_json_logging_includes_request_context() -> None:
    token = set_request_id("request-123")
    try:
        record = logging.LogRecord(
            name="yani.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="service started",
            args=(),
            exc_info=None,
        )
        assert RequestContextFilter().filter(record)

        payload = json.loads(JsonFormatter().format(record))
    finally:
        reset_request_id(token)

    assert payload["level"] == "INFO"
    assert payload["logger"] == "yani.test"
    assert payload["message"] == "service started"
    assert payload["request_id"] == "request-123"


def test_request_context_filter_has_safe_default() -> None:
    record = logging.LogRecord("yani.test", logging.INFO, __file__, 1, "ok", (), None)

    assert RequestContextFilter().filter(record)

    assert record.__dict__["request_id"] == "-"

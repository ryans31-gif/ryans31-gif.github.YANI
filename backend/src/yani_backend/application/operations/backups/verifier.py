"""Checksum verification for backup artifacts."""

import hashlib


def checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def verify(content: bytes, expected: str) -> bool:
    return checksum(content) == expected

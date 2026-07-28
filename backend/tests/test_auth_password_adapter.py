"""Focused unit tests for the pwdlib password adapter."""

from yani_backend.infrastructure.security.password import PwdlibPasswordHasher


def test_passwords_are_hashed_with_argon2_and_verified() -> None:
    hasher = PwdlibPasswordHasher()

    password_hash = hasher.hash_password("correct horse battery staple")

    assert password_hash.startswith("$argon2")
    assert password_hash != "correct horse battery staple"
    assert hasher.verify_password("correct horse battery staple", password_hash) is True
    assert hasher.verify_password("incorrect password", password_hash) is False


def test_unrecognized_password_hash_does_not_authenticate() -> None:
    hasher = PwdlibPasswordHasher()

    assert hasher.verify_password("any password", "not-a-recognized-hash") is False

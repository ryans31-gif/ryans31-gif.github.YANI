"""pwdlib password-hashing adapter."""

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError


class PwdlibPasswordHasher:
    """Hash passwords with pwdlib's recommended Argon2 configuration."""

    def __init__(self, password_hash: PasswordHash | None = None) -> None:
        self._password_hash = password_hash or PasswordHash.recommended()

    def hash_password(self, password: str) -> str:
        """Return an Argon2 password hash with an embedded random salt."""
        return self._password_hash.hash(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify a password; unrecognized stored hashes never authenticate."""
        try:
            return self._password_hash.verify(password, password_hash)
        except UnknownHashError:
            return False

"""The web site's one password, and the key that signs its login cookies.

Both live in one file under `~/.oris`, readable only by the account the site
runs as. Deleting the file is the reset: the setup page returns, and the next
start signs cookies with a new key, so every existing login stops working.
"""

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path
from typing import Any

from oris.config import ORIS_HOME

LOGIN_FILE = ORIS_HOME / "web-login.json"
MINIMUM_PASSWORD_LENGTH = 8
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)


class WebLogin:
    """The stored login, read once for its signing key and again per check."""

    def __init__(self, path: Path = LOGIN_FILE) -> None:
        self.path = path
        stored = self._read()
        # Before a password exists there is no file, so the key is made now and
        # written with the password, which keeps the setup login valid.
        self.secret_key: str = (
            stored["secret_key"] if stored else secrets.token_urlsafe(32)
        )

    def _read(self) -> dict[str, Any] | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def has_password(self) -> bool:
        return self.path.is_file()

    def set_password(self, password: str) -> None:
        """Store the first password. Refuses if one is already set."""
        if len(password) < MINIMUM_PASSWORD_LENGTH:
            raise ValueError(
                f"The password needs at least {MINIMUM_PASSWORD_LENGTH} characters."
            )
        salt = secrets.token_bytes(16)
        record = {
            "salt": salt.hex(),
            "hash": _hash(password, salt).hex(),
            "secret_key": self.secret_key,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # O_EXCL makes "only while no password exists" hold even when two
        # setup requests race each other.
        try:
            descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise PermissionError("A password is already set.") from None
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(record, file)

    def check(self, password: str) -> bool:
        stored = self._read()
        if stored is None:
            return False
        actual = _hash(password, bytes.fromhex(stored["salt"]))
        return hmac.compare_digest(actual, bytes.fromhex(stored["hash"]))

    def reset(self) -> None:
        self.path.unlink(missing_ok=True)

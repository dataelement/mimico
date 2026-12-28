"""Private storage for owner connections. The engine already locks the instance."""

import json
import os
import stat
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_CONTEXT = b"mimico/connections/v1"


def _private_file(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    f = os.fdopen(fd, "rb")
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
        or info.st_nlink != 1
    ):
        f.close()
        raise ValueError("Expected a private, owner-only file")
    return f


class Vault:
    """One authenticated snapshot, replaced atomically under the connections lock."""

    def __init__(self, home):
        self.path = home / "connections.enc"
        self._records = {}
        self._cipher = None
        key_file = os.environ.get("MIMICO_VAULT_KEY_FILE")
        if not key_file and not os.path.lexists(self.path):
            return
        try:
            if (
                not key_file
                or not Path(key_file).is_absolute()
                or Path(key_file).resolve().is_relative_to(home.resolve())
            ):
                raise ValueError
            with _private_file(key_file) as f:
                key = f.read(33)
            if len(key) != 32:
                raise ValueError
            self._cipher = AESGCM(key)
            if os.path.lexists(self.path):
                with _private_file(self.path) as f:
                    nonce, ciphertext = f.read(12), f.read()
                self._records = json.loads(
                    self._cipher.decrypt(nonce, ciphertext, _CONTEXT)
                )
                if not isinstance(self._records, dict):
                    raise ValueError
        except (ValueError, InvalidTag, OSError, RuntimeError):
            raise RuntimeError(
                "Cannot open owner connections. Check the encrypted data and the "
                "private 32-byte MIMICO_VAULT_KEY_FILE outside MIMICO_HOME."
            ) from None

    @property
    def persistent(self):
        return self._cipher is not None

    def get(self, name):
        return self._records.get(name)

    def save(self, name, value):
        if not self.persistent or self.get(name) == value:
            return
        records = self._records.copy()
        if value is None:
            records.pop(name, None)
        else:
            records[name] = value
        nonce = os.urandom(12)
        ciphertext = self._cipher.encrypt(nonce, json.dumps(records).encode(), _CONTEXT)
        # Only encrypted bytes ever reach the temporary file or the instance volume.
        folder = self.path.parent
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
            try:
                temp.write(nonce + ciphertext)
                temp.flush()
                os.fsync(temp.fileno())
                os.replace(temp.name, self.path)
                self._records = records
                fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            finally:
                Path(temp.name).unlink(missing_ok=True)

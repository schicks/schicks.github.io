"""Where records live. A backend stores bytes by key, with conditional writes."""

from __future__ import annotations

import fcntl
import hashlib
import os
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol


class Conflict(Exception):
    """Another writer got there first."""


class Backend(Protocol):
    def read(self, key: str) -> tuple[bytes, str] | None:
        """The bytes at key and their version, or None if there are none."""
        ...

    def write(self, key: str, data: bytes, expected: str | None) -> str:
        """Replace the version `expected` (None: create) and return the new one.

        Raises Conflict if what is stored is not `expected`.
        """
        ...

    def list(self, prefix: str) -> dict[str, datetime]:
        """Every key under the key prefix, which ends in a slash, in key order,
        with when it was last written. Must not read what is stored.
        """
        ...


def _version(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalBackend:
    """A directory on a local Unix filesystem."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root)

    def read(self, key: str) -> tuple[bytes, str] | None:
        try:
            data = (self.root / key).read_bytes()
        except FileNotFoundError:
            return None
        return data, _version(data)

    def write(self, key: str, data: bytes, expected: str | None) -> str:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock():
            current = self.read(key)
            if (current[1] if current else None) != expected:
                raise Conflict(f"{key} was changed by another writer")
            # Write beside the target and rename, so a crash leaves no half file.
            handle, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
            with os.fdopen(handle, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        return _version(data)

    def list(self, prefix: str) -> dict[str, datetime]:
        found = sorted(
            (path.relative_to(self.root).as_posix(), path)
            for path in (self.root / prefix).rglob("*")
            if path.is_file() and path.suffix != ".tmp"
        )
        return {
            key: datetime.fromtimestamp(path.stat().st_mtime, UTC)
            for key, path in found
        }

    @contextmanager
    def _lock(self) -> Generator[None]:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.root / ".lock", "a") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield

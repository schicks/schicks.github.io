"""A dataclass saved to and loaded from a backend. It knows nothing of Stages."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import TypeAdapter

from stages.backend import Backend

T = TypeVar("T")


class Persisted(Generic[T]):
    """One dataclass at one key. Saving fails if someone else saved since."""

    def __init__(self, backend: Backend, key: str, type_: type[T]) -> None:
        self._backend = backend
        self._key = key
        self._adapter = TypeAdapter(type_)
        self._version: str | None = None

    def load(self) -> T | None:
        found = self._backend.read(self._key)
        if found is None:
            self._version = None
            return None
        data, self._version = found
        return self._adapter.validate_json(data)

    def save(self, value: T) -> None:
        data = self._adapter.dump_json(value)
        self._version = self._backend.write(self._key, data, self._version)

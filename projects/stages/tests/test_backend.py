from pathlib import Path

import pytest

from stages import Conflict, LocalBackend


def test_create_then_replace(tmp_path: Path) -> None:
    backend = LocalBackend(tmp_path)
    assert backend.read("a/b.json") is None
    first = backend.write("a/b.json", b"1", None)
    second = backend.write("a/b.json", b"2", first)
    assert backend.read("a/b.json") == (b"2", second)
    assert backend.list("a/") == ["a/b.json"]


def test_stale_writes_are_rejected(tmp_path: Path) -> None:
    backend = LocalBackend(tmp_path)
    first = backend.write("k", b"1", None)
    backend.write("k", b"2", first)
    with pytest.raises(Conflict):
        backend.write("k", b"3", first)
    with pytest.raises(Conflict):
        backend.write("k", b"3", None)

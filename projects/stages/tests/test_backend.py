from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from stages import Backend, Conflict, LocalBackend
from stages.s3 import S3Backend


@pytest.fixture(params=["local", "s3", "s3 under a prefix"])
def backend(request: pytest.FixtureRequest, tmp_path: Path) -> Backend:
    if request.param == "local":
        return LocalBackend(tmp_path)
    bucket: str = request.getfixturevalue("s3").bucket
    return S3Backend(bucket, "" if request.param == "s3" else "/some/prefix/")


def test_create_then_replace(backend: Backend) -> None:
    assert backend.read("a/b.json") is None
    first = backend.write("a/b.json", b"1", None)
    second = backend.write("a/b.json", b"2", first)
    assert backend.read("a/b.json") == (b"2", second)
    ((key, modified),) = backend.list("a/").items()
    assert key == "a/b.json"
    assert abs(datetime.now(UTC) - modified) < timedelta(minutes=1)
    assert backend.list("b/") == {}


def test_stale_writes_are_rejected(backend: Backend) -> None:
    first = backend.write("k", b"1", None)
    backend.write("k", b"2", first)
    with pytest.raises(Conflict):
        backend.write("k", b"3", first)
    with pytest.raises(Conflict):
        backend.write("k", b"3", None)
    with pytest.raises(Conflict):
        backend.write("missing", b"3", first)


def test_list_goes_past_one_page(backend: Backend) -> None:
    if isinstance(backend, LocalBackend):
        pytest.skip("only S3 pages")
    for number in range(1001):
        backend.write(f"many/{number:04}", b"", None)
    assert len(backend.list("many/")) == 1001

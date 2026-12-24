from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass

import boto3
import pytest
import requests
from moto.server import ThreadedMotoServer

BUCKET = "stages-test"


@dataclass(frozen=True)
class FakeS3:
    bucket: str
    env: dict[str, str]


@pytest.fixture
def s3(monkeypatch: pytest.MonkeyPatch) -> Generator[FakeS3]:
    """A fake S3 served over HTTP, so other processes can reach it too."""
    server = ThreadedMotoServer(port=0, verbose=False)
    server.start()
    host, port = server.get_host_and_port()
    env = {
        "AWS_ENDPOINT_URL": f"http://{host}:{port}",
        "AWS_ACCESS_KEY_ID": "test",
        "AWS_SECRET_ACCESS_KEY": "test",
        "AWS_DEFAULT_REGION": "us-east-1",
        # Never let a developer's profile or proxy send this to real AWS.
        "NO_PROXY": host,
        "no_proxy": host,
    }
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    boto3.client("s3").create_bucket(Bucket=BUCKET)  # pyright: ignore[reportUnknownMemberType]
    yield FakeS3(BUCKET, env)
    # The fake keeps its data for the life of the process, so clear it.
    requests.post(f"{env['AWS_ENDPOINT_URL']}/moto-api/reset", timeout=5)
    server.stop()

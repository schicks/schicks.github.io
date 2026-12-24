"""Records in S3. Needs the `s3` extra: pip install 'stages[s3]'."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import ClientError

from stages.backend import Conflict

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

# What S3 answers when a conditional write loses: the version differs, another
# write to the key is in flight, or the object to replace has gone.
_LOST = {"PreconditionFailed", "ConditionalRequestConflict", "NoSuchKey"}


def _code(error: ClientError) -> str:
    return error.response.get("Error", {}).get("Code", "")


class S3Backend:
    """A bucket, optionally under a key prefix. A version is an object's ETag."""

    def __init__(
        self, bucket: str, prefix: str = "", client: S3Client | None = None
    ) -> None:
        self.bucket = bucket
        stripped = prefix.strip("/")
        self.prefix = f"{stripped}/" if stripped else ""
        self.client: S3Client = client or boto3.client("s3")  # pyright: ignore[reportUnknownMemberType]

    def read(self, key: str) -> tuple[bytes, str] | None:
        try:
            found = self.client.get_object(Bucket=self.bucket, Key=self.prefix + key)
        except ClientError as error:
            if _code(error) == "NoSuchKey":
                return None
            raise
        return found["Body"].read(), found["ETag"]

    def write(self, key: str, data: bytes, expected: str | None) -> str:
        full = self.prefix + key
        try:
            if expected is None:
                written = self.client.put_object(
                    Bucket=self.bucket, Key=full, Body=data, IfNoneMatch="*"
                )
            else:
                written = self.client.put_object(
                    Bucket=self.bucket, Key=full, Body=data, IfMatch=expected
                )
        except ClientError as error:
            if _code(error) in _LOST:
                raise Conflict(f"{key} was changed by another writer") from error
            raise
        return written["ETag"]

    def list(self, prefix: str) -> dict[str, datetime]:
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=self.prefix + prefix
        )
        found = sorted(
            (item["Key"].removeprefix(self.prefix), item["LastModified"])
            for page in pages
            for item in page.get("Contents", [])
            if "Key" in item and "LastModified" in item
        )
        return dict(found)

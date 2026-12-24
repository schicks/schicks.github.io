from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, assert_type

from stage import After, Stage


class HasBucket(Protocol):
    @property
    def bucket(self) -> str: ...


@dataclass(frozen=True)
class Export:
    bucket: str
    day: str


@dataclass(frozen=True)
class Other:
    name: str


class Download(Stage[HasBucket, None, list[str]]):
    def run(self, params: HasBucket, prefix: None) -> list[str]:
        return [params.bucket]


# Keeps the earlier Output by putting it in its own.
class Parse(Stage[HasBucket, list[str], After[list[str], int]]):
    def run(self, params: HasBucket, prefix: list[str]) -> After[list[str], int]:
        return After(prefix, len(prefix))


class Report(Stage[Export, After[list[str], int], str]):
    def run(self, params: Export, prefix: After[list[str], int]) -> str:
        return f"{params.day}: {prefix.output} of {prefix.prefix}"


class Start(Stage[Export, None, None]):
    def run(self, params: Export, prefix: None) -> None:
        return None


class Unrelated(Stage[Other, str, str]): ...


# The first Stage's Params is the chain's Params; later ones may ask for less.
job = Start().then(Download()).then(Parse()).then(Report())
assert_type(job, Stage[Export, None, str])
print(job.run(Export("b", "2026-12-24"), None))
# A sub-chain can be grouped when its head asks for no less than its tail.
grouped = Start().then(Download().then(Parse())).then(Report())
assert_type(grouped, Stage[Export, None, str])
print(grouped.run(Export("b", "2026-12-24"), None))


def grouping_limit() -> None:
    # Download only asks for a bucket, so a sub-chain it heads cannot take Report.
    Download().then(Parse().then(Report()))  # type: ignore


def rejected() -> None:
    Start().then(Unrelated())  # type: ignore
    Start().then(Report())  # type: ignore
    Download().then(Parse()).then(Report())  # type: ignore


class Wide(Stage[HasBucket, None, None]): ...


class Narrow(Stage[Export, None, None]): ...


def params_must_match_the_first() -> None:
    assert_type(Narrow().then(Wide()), Stage[Export, None, None])
    Wide().then(Narrow())  # type: ignore

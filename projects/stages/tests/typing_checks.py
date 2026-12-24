"""Checked by mypy and pyright, never run. Each ignored line must be an error."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, assert_type

from stages import After, Stage


class HasBucket(Protocol):
    @property
    def bucket(self) -> str: ...


@dataclass(frozen=True)
class Export:
    bucket: str


@dataclass(frozen=True)
class Other:
    name: str


class Start(Stage[Export, None, None]): ...


class Download(Stage[HasBucket, None, list[str]]): ...


class Parse(Stage[HasBucket, list[str], After[list[str], int]]): ...


class Report(Stage[Export, After[list[str], int], str]): ...


class Unrelated(Stage[Other, None, None]): ...


def accepted() -> None:
    job = Start().then(Download()).then(Parse()).then(Report())
    assert_type(job, Stage[Export, None, str])
    assert_type(Start().then(Download().then(Parse())), Stage[Export, None, After[list[str], int]])


def rejected() -> None:
    Start().then(Unrelated())  # type: ignore
    Start().then(Report())  # type: ignore
    Download().then(Parse()).then(Report())  # type: ignore
    Download().then(Parse().then(Report()))  # type: ignore

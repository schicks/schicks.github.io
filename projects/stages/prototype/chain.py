from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar, assert_type

from typing_extensions import Self

P = TypeVar("P")
O = TypeVar("O")
S = TypeVar("S")


class Stage(Generic[P, O]):
    output: O

    def __init__(self, prefix: P) -> None:
        self.prefix = prefix

    def run(self) -> O:
        raise NotImplementedError

    def then(self, nxt: Callable[[Self], S]) -> S:
        return nxt(self)


class Start(Stage[None, None]): ...


def job() -> Start:
    return Start(None)


@dataclass
class Raw:
    files: list[str]


@dataclass
class Table:
    rows: int


class Download(Stage[Start, Raw]): ...


class Transform(Stage[Download, Table]):
    def run(self) -> Table:
        assert_type(self.prefix.output, Raw)
        return Table(len(self.prefix.output.files))


class Load(Stage[Transform, None]):
    def run(self) -> None:
        assert_type(self.prefix.output, Table)
        assert_type(self.prefix.prefix.output, Raw)


# A reusable Stage: it can follow anything whose Output is a Table.
class HasTable(Protocol):
    @property
    def output(self) -> Table: ...

    def then(self, nxt: Callable[[Self], S]) -> S: ...


PT = TypeVar("PT", bound=HasTable)


class Audit(Stage[PT, int]):
    def run(self) -> int:
        return self.prefix.output.rows


def valid() -> None:
    job().then(Download).then(Transform).then(Load)
    job().then(Download).then(Transform).then(Audit)


def rejected() -> None:
    job().then(Transform)  # type: ignore
    job().then(Download).then(Load)  # type: ignore
    job().then(Download).then(Audit)  # type: ignore

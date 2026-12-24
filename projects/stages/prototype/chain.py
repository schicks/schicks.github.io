from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar, assert_type

P = TypeVar("P")
O = TypeVar("O")
A_co = TypeVar("A_co", covariant=True)
S = TypeVar("S")


class Stage(Generic[P, O]):
    output: O

    def __init__(self, prefix: P) -> None:
        self.prefix = prefix

    def run(self) -> O:
        raise NotImplementedError


class Pipe(Generic[A_co]):
    """A chain whose last Stage is A_co."""

    def then(self, nxt: Callable[[A_co], S]) -> Pipe[S]:
        raise NotImplementedError


class Start: ...


def job() -> Pipe[Start]:
    raise NotImplementedError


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

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar, assert_type

from chain import HasTable, Pipe, Raw, Stage, Start, Table, job

P = TypeVar("P")
O = TypeVar("O")
O_co = TypeVar("O_co", covariant=True)


class Produces(Protocol[O_co]):
    @property
    def output(self) -> O_co: ...


class Composite(Stage[P, O]):
    """A Stage made of Substages. Its chain starts from its own Prefix."""

    @staticmethod
    def substages(start: Pipe[P]) -> Pipe[Produces[O]]:
        raise NotImplementedError


@dataclass
class Report:
    text: str


class Download(Stage[Start, Raw]): ...


# A composite tied to one predecessor.
class Parse(Stage[Download, list[str]]):
    def run(self) -> list[str]:
        # The first Substage reads the outer Prefix directly.
        assert_type(self.prefix.output, Raw)
        return self.prefix.output.files


class Count(Stage[Parse, Table]):
    def run(self) -> Table:
        assert_type(self.prefix.output, list[str])
        assert_type(self.prefix.prefix.output, Raw)  # outer, one level further
        return Table(len(self.prefix.output))


class Ingest(Composite[Download, Table]):
    @staticmethod
    def substages(start: Pipe[Download]) -> Pipe[Produces[Table]]:
        # Named steps must type-check too, not only a single return expression.
        parsed = start.then(Parse)
        counted = parsed.then(Count)
        return counted


class Summarise(Stage[Ingest, Report]):
    def run(self) -> Report:
        assert_type(self.prefix.output, Table)
        # Ingest's Substages are hidden: behind it is just Download.
        assert_type(self.prefix.prefix, Download)
        return Report(str(self.prefix.output.rows))


# A reusable composite, nested inside another one.
PT = TypeVar("PT", bound=HasTable)


class Double(Stage[PT, Table]):
    def run(self) -> Table:
        return Table(self.prefix.output.rows * 2)


class Describe(Stage[Double[PT], Report]):
    def run(self) -> Report:
        assert_type(self.prefix.output, Table)
        assert_type(self.prefix.prefix.output, Table)
        return Report(str(self.prefix.output.rows))


class Reporting(Composite[PT, Report], Generic[PT]):
    @staticmethod
    def substages(start: Pipe[PT]) -> Pipe[Produces[Report]]:
        return start.then(Double).then(Describe)


class Publish(Composite[Ingest, Report]):
    @staticmethod
    def substages(start: Pipe[Ingest]) -> Pipe[Produces[Report]]:
        return start.then(Reporting)


# A whole Job as a single composite Stage.
class Nightly(Composite[Start, Report]):
    @staticmethod
    def substages(start: Pipe[Start]) -> Pipe[Produces[Report]]:
        return start.then(Download).then(Ingest).then(Publish)


def valid() -> None:
    job().then(Nightly)
    job().then(Download).then(Ingest).then(Summarise)
    job().then(Download).then(Ingest).then(Reporting)


# Wrong wiring, each of which must be rejected.
class WrongOrder(Composite[Download, Table]):
    @staticmethod
    def substages(start: Pipe[Download]) -> Pipe[Produces[Table]]:
        return start.then(Count)  # type: ignore


class WrongResult(Composite[Download, Table]):
    @staticmethod
    def substages(start: Pipe[Download]) -> Pipe[Produces[Table]]:
        return start.then(Parse)  # type: ignore


class WrongDeclaration(Composite[Download, Table]):
    @staticmethod
    def substages(start: Pipe[Download]) -> Pipe[Produces[Report]]:  # type: ignore
        raise NotImplementedError


def rejected() -> None:
    job().then(Ingest)  # type: ignore
    # A Substage cannot be followed from outside its composite.
    job().then(Download).then(Ingest).then(Count)  # type: ignore
    job().then(Download).then(Reporting)  # type: ignore

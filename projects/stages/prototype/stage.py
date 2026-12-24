from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

In = TypeVar("In", contravariant=True)
Out = TypeVar("Out")
P = TypeVar("P")
Q = TypeVar("Q")
R = TypeVar("R")
P_co = TypeVar("P_co", covariant=True)
O_co = TypeVar("O_co", covariant=True)


@dataclass(frozen=True)
class After(Generic[P_co, O_co]):
    """What has completed: everything before, then the latest Output."""

    prefix: P_co
    output: O_co


class Stage(Generic[In, Out]):
    def advance(self, prefix: In) -> Out:
        raise NotImplementedError

    def then(self: Stage[P, Q], nxt: Stage[Q, R]) -> Stage[P, R]:
        return _Then(self, nxt)


class _Then(Stage[P, R]):
    def __init__(self, first: Stage[P, Q], second: Stage[Q, R]) -> None:
        def advance(prefix: P) -> R:
            return second.advance(first.advance(prefix))

        self._advance = advance

    def advance(self, prefix: P) -> R:
        return self._advance(prefix)


class Step(Stage[P, After[P, R]]):
    """What an author subclasses."""

    def run(self, prefix: P) -> R:
        raise NotImplementedError

    def advance(self, prefix: P) -> After[P, R]:
        print("running", type(self).__name__)  # persistence would go here
        return After(prefix, self.run(prefix))

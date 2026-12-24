from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

Params = TypeVar("Params", contravariant=True)
In = TypeVar("In")
Out = TypeVar("Out")
Next = TypeVar("Next")
P = TypeVar("P", covariant=True)
O = TypeVar("O", covariant=True)


@dataclass(frozen=True)
class After(Generic[P, O]):
    prefix: P
    output: O


class Stage(Generic[Params, In, Out]):
    def run(self, params: Params, prefix: In) -> Out:
        raise NotImplementedError

    def then(self, nxt: Stage[Params, Out, Next]) -> Stage[Params, In, Next]:
        return _Then(self, nxt)


class _Then(Stage[Params, In, Out]):
    """run() here only hands on; the work is in the two parts."""

    def __init__(self, first: Stage[Params, In, Next], second: Stage[Params, Next, Out]) -> None:
        self.first = first
        self.second = second

    def run(self, params: Params, prefix: In) -> Out:
        return self.second.run(params, self.first.run(params, prefix))

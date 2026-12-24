"""Stage and composition. Nothing here knows about persistence."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar, cast

Params = TypeVar("Params", contravariant=True)
In = TypeVar("In")
Out = TypeVar("Out")
Next = TypeVar("Next")
P = TypeVar("P", covariant=True)
O = TypeVar("O", covariant=True)


@dataclass(frozen=True)
class After(Generic[P, O]):
    """An Output that carries the Prefix forward along with a new value."""

    prefix: P
    output: O


class Stage(Generic[Params, In, Out]):
    """Subclass and override run(). Dataclass fields on a subclass are Progress."""

    _save: Callable[[], None] | None = None

    def run(self, params: Params, prefix: In) -> Out:
        """Does nothing, which is only valid for a Stage whose Output is None."""
        return cast(Out, None)

    def save(self) -> None:
        """Persist Progress now. Does nothing outside an App."""
        if self._save is not None:
            self._save()

    def then(self, nxt: Stage[Params, Out, Next]) -> Stage[Params, In, Next]:
        return _Then(self, nxt)

    def __or__(self, nxt: Stage[Params, Out, Next]) -> Stage[Params, In, Next]:
        """`a | b` is `a.then(b)`."""
        return self.then(nxt)

    def parts(self) -> list[Stage[Params, object, object]]:
        """The uncomposed Stages, in the order they run."""
        return [cast("Stage[Params, object, object]", self)]


class _Then(Stage[Params, In, Out]):
    def __init__(
        self, first: Stage[Params, In, Next], second: Stage[Params, Next, Out]
    ) -> None:
        self._parts: list[Stage[Params, object, object]] = [
            *first.parts(),
            *second.parts(),
        ]

        def both(params: Params, prefix: In) -> Out:
            return second.run(params, first.run(params, prefix))

        self._both = both

    def run(self, params: Params, prefix: In) -> Out:
        return self._both(params, prefix)

    def parts(self) -> list[Stage[Params, object, object]]:
        return self._parts

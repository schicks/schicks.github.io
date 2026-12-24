"""Makes a Stage out of a function."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import TypeVar, cast, get_type_hints

from stages.stage import Stage

P = TypeVar("P")
I = TypeVar("I")
R = TypeVar("R")


def lift(function: Callable[[P, I], R]) -> Stage[P, I, R]:
    """A Stage that runs function(params, prefix) and persists what it returns.

    The function's name is the Stage's name, and its annotations are the types.
    For Progress, subclass Stage instead.
    """
    name = getattr(function, "__name__", "")
    if not name.isidentifier():
        raise TypeError(f"lift needs a named function, not {function!r}")
    arguments = list(inspect.signature(function).parameters)
    if len(arguments) != 2:
        raise TypeError(f"{name} must take exactly (params, prefix)")

    def run(self: Stage[P, I, R], params: P, prefix: I) -> R:
        return function(params, prefix)

    # Under run()'s names, whatever the function calls its arguments.
    hints = get_type_hints(function)
    names = dict(zip([*arguments, "return"], ["params", "prefix", "return"]))
    run.__annotations__ = {names[key]: hint for key, hint in hints.items()}

    # A class of its own, because a Stage is named by its class.
    cls = type(name, (Stage,), {"run": run, "__module__": function.__module__})
    return cast("Stage[P, I, R]", cls())

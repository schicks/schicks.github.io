from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from pathlib import Path

import pytest

from stages import After, App, LocalBackend, lift

calls: list[str] = []


@dataclass(frozen=True)
class Params:
    day: str


@dataclass(frozen=True)
class Found:
    names: list[str]


@lift
def find(params: Params, nothing: None) -> Found:
    calls.append("find")
    return Found([params.day])


@lift
def number(p: Params, found: Found) -> After[Found, int]:
    calls.append("number")
    return After(found, len(found.names))


@lift
def describe(params: Params, prefix: After[Found, int]) -> str:
    calls.append("describe")
    if calls.count("describe") == 1:
        raise RuntimeError("boom")
    return f"{prefix.output} on {prefix.prefix.names[0]}"


def test_lifted_functions_persist_and_resume(tmp_path: Path) -> None:
    calls.clear()
    app = App(LocalBackend(tmp_path), {"j": find | number | describe})

    with pytest.raises(RuntimeError):
        app.run("j", Params("monday"))
    assert app.run("j", Params("monday")) == "1 on monday"

    assert calls == ["find", "number", "describe", "describe"]
    (status,) = app.status("j")
    assert [s.name for s in status.stages] == ["find", "number", "describe"]


def test_the_same_function_twice_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="several Stages"):
        App(LocalBackend(tmp_path), {"j": find | find})  # type: ignore


def test_functions_without_a_name_or_types_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(TypeError, match="named function"):
        lift(lambda params, prefix: None)
    with pytest.raises(TypeError, match="named function"):
        lift(partial(max))

    def untyped(params: Params, prefix: None) -> int:
        return 1

    del untyped.__annotations__["return"]

    with pytest.raises(TypeError, match="return type"):
        App(LocalBackend(tmp_path), {"j": lift(untyped)})

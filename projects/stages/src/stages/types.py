"""Reads a Stage's runtime types from its annotations, and describes their shape."""

from __future__ import annotations

from typing import Any, TypeVar, cast, get_args, get_origin, get_type_hints

from pydantic import TypeAdapter

from stages.stage import Stage

AnyStage = Stage[Any, Any, Any]

# Schema keywords that can change without the persisted data changing shape.
_COSMETIC = {"title", "description", "default"}
_NAMED = {"properties", "$defs"}


def _declared(cls: type[AnyStage]) -> tuple[Any, ...]:
    """The arguments given to Stage[...] by the class or a base of it."""
    for klass in cls.__mro__:
        for base in klass.__dict__.get("__orig_bases__", ()):
            if get_origin(base) is Stage:
                return get_args(base)
    raise TypeError(f"{cls.__name__} must subclass Stage[Params, In, Out]")


def _concrete(annotation: Any, cls: type[AnyStage], what: str) -> Any:
    if isinstance(annotation, TypeVar):
        raise TypeError(f"{cls.__name__} needs a concrete {what} type")
    return annotation


def _inherits_run(cls: type[AnyStage]) -> bool:
    return cast("object", cls.run) is cast("object", Stage.run)  # pyright: ignore[reportUnknownMemberType]


def params_type(cls: type[AnyStage]) -> Any:
    if _inherits_run(cls):
        return _concrete(_declared(cls)[0], cls, "Params")
    hints = get_type_hints(cls.run)
    if "params" not in hints:
        raise TypeError(f"{cls.__name__}.run must annotate `params`")
    return _concrete(hints["params"], cls, "Params")


def output_type(cls: type[AnyStage]) -> Any:
    if _inherits_run(cls):
        if _declared(cls)[2] not in (None, type(None)):
            raise TypeError(
                f"{cls.__name__} has no run(), so its Output type must be None"
            )
        return type(None)
    hints = get_type_hints(cls.run)
    if "return" not in hints:
        raise TypeError(f"{cls.__name__}.run must annotate its return type")
    return _concrete(hints["return"], cls, "Output")


def shape(annotation: Any) -> object:
    """A JSON description of how values of a type are persisted."""

    def strip(node: object) -> object:
        if isinstance(node, list):
            return [strip(item) for item in cast("list[object]", node)]
        if not isinstance(node, dict):
            return node
        result: dict[str, object] = {}
        for key, value in cast("dict[str, object]", node).items():
            if key in _NAMED:
                # These map names, which may well be "title", to schemas.
                named = cast("dict[str, object]", value)
                result[key] = {name: strip(item) for name, item in named.items()}
            elif key not in _COSMETIC:
                result[key] = strip(value)
        return result

    adapter: TypeAdapter[Any] = TypeAdapter(annotation)
    return strip(adapter.json_schema())

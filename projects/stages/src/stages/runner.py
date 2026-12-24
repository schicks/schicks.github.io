"""Runs a Job's Stages against a backend, skipping the ones already done."""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Any, Literal, cast, get_args, get_origin, get_type_hints

from pydantic import TypeAdapter

from stages.backend import Backend
from stages.deadline import deadline
from stages.job import Job
from stages.persisted import Persisted
from stages.stage import After
from stages.types import AnyStage, output_type, params_type, shape

log = logging.getLogger("stages")


class FingerprintMismatch(Exception):
    """Stored records were written by a differently shaped Job."""


@dataclasses.dataclass
class StageRecord:
    status: Literal["started", "done"]
    run_count: int
    fingerprint: str
    progress: dict[str, Any] = dataclasses.field(default_factory=dict[str, Any])
    output: Any = None
    # True when the Output was After(prefix, x) and only x is stored.
    carried: bool = False
    # Kept for `status`. Records written before these existed have none.
    params: Any = None
    first_started: datetime | None = None
    last_written: datetime | None = None


def _digest(value: object) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def _progress_types(stage: AnyStage) -> dict[str, Any]:
    if not dataclasses.is_dataclass(stage):
        return {}
    hints = get_type_hints(type(stage))
    return {f.name: hints[f.name] for f in dataclasses.fields(stage)}


class LoadedJob:
    """A Job under its name, checked and ready to run."""

    def __init__(self, name: str, job: Job) -> None:
        if not name or "/" in name or name.startswith("."):
            raise ValueError(f"{name!r} is not a usable Job name")
        self.name = name
        self.timeout = job.timeout
        self.grace = job.grace
        self.stages: list[AnyStage] = list(job.stage.parts())

        names = [type(s).__name__ for s in self.stages]
        repeated = sorted({n for n in names if names.count(n) > 1})
        if repeated:
            raise ValueError(f"Job {name!r} has several Stages named {repeated}")

        self.params_type: Any = params_type(type(self.stages[0]))
        self.params: TypeAdapter[Any] = TypeAdapter(self.params_type)
        # A set has no stable order, so it cannot take part in the Params hash.
        if '"uniqueItems": true' in json.dumps(shape(self.params_type)):
            raise TypeError(f"Job {name!r}: Params cannot contain sets")

        self.fingerprint = _digest(
            [
                {
                    "stage": type(s).__name__,
                    "output": shape(output_type(type(s))),
                    "progress": {
                        field: shape(t) for field, t in _progress_types(s).items()
                    },
                }
                for s in self.stages
            ]
        )

    def instance_id(self, params: Any) -> str:
        return _digest(self.params.dump_python(params, mode="json"))

    def run(self, backend: Backend, params: Any) -> Any:
        """Bring the Instance for these Params to done and return the Output."""
        instance = f"{self.name}/{self.instance_id(params)}/"
        with deadline(self.timeout, self.grace):
            self._check_fingerprints(backend, instance)
            value: Any = None
            for template in self.stages:
                # A copy, so Progress never leaks from one Run into the next.
                stage = copy.deepcopy(template)
                value = self._run_stage(backend, instance, stage, params, value)
            return value

    def _check_fingerprints(self, backend: Backend, instance: str) -> None:
        for key in backend.list(instance):
            record = Persisted(backend, key, StageRecord).load()
            if record is not None and record.fingerprint != self.fingerprint:
                raise FingerprintMismatch(
                    f"{key} was written by a differently shaped Job {self.name!r}. "
                    f"Delete {instance} from the backend to start over."
                )

    def _run_stage(
        self,
        backend: Backend,
        instance: str,
        stage: AnyStage,
        params: Any,
        prefix: Any,
    ) -> Any:
        name = type(stage).__name__
        stored = Persisted(backend, f"{instance}{name}.json", StageRecord)
        record = stored.load()
        if record is not None and record.status == "done":
            log.info("%s: already done", name)
            return self._decode(stage, record, prefix)

        progress = _progress_types(stage)
        if record is None:
            record = StageRecord("started", 0, self.fingerprint)
            record.first_started = datetime.now(UTC)
        else:
            for field, value in record.progress.items():
                setattr(stage, field, TypeAdapter(progress[field]).validate_python(value))
        record.run_count += 1
        record.params = self.params.dump_python(params, mode="json")

        def save() -> None:
            record.progress = {
                field: TypeAdapter(t).dump_python(getattr(stage, field), mode="json")
                for field, t in progress.items()
            }
            record.last_written = datetime.now(UTC)
            stored.save(record)

        save()
        log.info("%s: running (run count %d)", name, record.run_count)
        stage._save = save  # pyright: ignore[reportPrivateUsage]
        output = stage.run(params, prefix)
        self._encode(stage, record, prefix, output)
        record.status = "done"
        save()
        log.info("%s: done", name)
        # Read back what was stored, so a resumed Run sees exactly the same value.
        return self._decode(stage, record, prefix)

    def _encode(
        self, stage: AnyStage, record: StageRecord, prefix: Any, output: Any
    ) -> None:
        declared: Any = output_type(type(stage))
        record.carried = (
            isinstance(output, After)
            and get_origin(declared) is After
            and output.prefix is prefix  # pyright: ignore[reportUnknownMemberType]
        )
        if record.carried:
            declared = get_args(declared)[1]
            output = cast("After[Any, Any]", output).output
        adapter: TypeAdapter[Any] = TypeAdapter(declared)
        # Fail here, not on a later Run, if the value does not match its type.
        value = adapter.dump_python(output, mode="json", warnings="error")
        adapter.validate_python(value)
        record.output = value

    def _decode(self, stage: AnyStage, record: StageRecord, prefix: Any) -> Any:
        declared: Any = output_type(type(stage))
        if record.carried:
            declared = get_args(declared)[1]
        value: Any = TypeAdapter(declared).validate_python(record.output)
        return After(prefix, value) if record.carried else value

"""Reads what Runs have persisted. It never writes, and cannot tell what is running."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Literal

from stages.backend import Backend
from stages.persisted import Persisted
from stages.runner import LoadedJob, StageRecord


@dataclass(frozen=True)
class StageStatus:
    name: str
    # "incomplete" may be running right now or may have died. "dead" has been
    # quiet for longer than the Job's timeout allows a Run to last.
    state: Literal["done", "incomplete", "dead", "not started"]
    run_count: int = 0
    first_started: datetime | None = None
    last_written: datetime | None = None


@dataclass(frozen=True)
class InstanceStatus:
    id: str
    params: Any
    # "outdated": written by a differently shaped Job, so a Run would refuse it.
    state: Literal["done", "incomplete", "dead", "outdated"]
    stages: list[StageStatus]

    @property
    def last_written(self) -> datetime | None:
        times = [s.last_written for s in self.stages if s.last_written]
        return max(times, default=None)


def _stage(name: str, record: StageRecord | None) -> StageStatus:
    if record is None:
        return StageStatus(name, "not started")
    return StageStatus(
        name,
        "done" if record.status == "done" else "incomplete",
        record.run_count,
        record.first_started,
        record.last_written,
    )


def _instance(
    job: LoadedJob, id: str, records: dict[str, StageRecord]
) -> InstanceStatus:
    current = [type(s).__name__ for s in job.stages]
    outdated = any(r.fingerprint != job.fingerprint for r in records.values())
    # An outdated Instance may hold Stages the Job no longer has.
    names = current + sorted(set(records) - set(current))
    if outdated:
        names = [n for n in names if n in records]
    stages = [_stage(n, records.get(n)) for n in names]
    params = next((r.params for r in records.values() if r.params is not None), None)
    if outdated:
        return InstanceStatus(id, params, "outdated", stages)
    if all(s.state == "done" for s in stages):
        return InstanceStatus(id, params, "done", stages)
    status = InstanceStatus(id, params, "incomplete", stages)
    if not _is_dead(job, status.last_written):
        return status
    stages = [
        replace(s, state="dead") if s.state == "incomplete" else s for s in stages
    ]
    return InstanceStatus(id, params, "dead", stages)


def _is_dead(job: LoadedJob, last_written: datetime | None) -> bool:
    """Whether every Run that could have written this must have ended."""
    if job.timeout is None or last_written is None:
        return False
    return datetime.now(UTC) - last_written > job.timeout + job.grace


def recent(job: LoadedJob, backend: Backend) -> list[str]:
    """Every Instance id of the Job, most recently written first. Reads no records."""
    written: dict[str, datetime] = {}
    for key, modified in backend.list(f"{job.name}/").items():
        id = key.split("/")[1]
        written[id] = max(modified, written.get(id, modified))
    return sorted(written, key=lambda id: written[id], reverse=True)


def read(job: LoadedJob, backend: Backend, ids: Sequence[str]) -> list[InstanceStatus]:
    """The named Instances that have records, most recently written first."""
    found: dict[str, dict[str, StageRecord]] = {}
    for id in ids:
        for key in backend.list(f"{job.name}/{id}/"):
            record = Persisted(backend, key, StageRecord).load()
            if record is not None:
                file = key.rsplit("/", 1)[1]
                found.setdefault(id, {})[file.removesuffix(".json")] = record
    statuses = [_instance(job, i, records) for i, records in found.items()]

    def written(status: InstanceStatus) -> float:
        return status.last_written.timestamp() if status.last_written else 0

    return sorted(statuses, key=written, reverse=True)


def _time(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%SZ") if value else "-"


def _params(value: Any) -> str:
    return "-" if value is None else json.dumps(value, separators=(",", ":"))


def summary(statuses: Sequence[InstanceStatus]) -> str:
    """One line per Instance."""
    lines = [f"{'STATE':<10}  {'DONE':<5}  {'LAST WRITTEN':<20}  PARAMS"]
    for status in statuses:
        done = sum(s.state == "done" for s in status.stages)
        lines.append(
            f"{status.state:<10}  {f'{done}/{len(status.stages)}':<5}  "
            f"{_time(status.last_written):<20}  {_params(status.params)}"
        )
    return "\n".join(lines)


def detail(status: InstanceStatus) -> str:
    """One line per Stage of an Instance."""
    width = max(len("STAGE"), *(len(s.name) for s in status.stages))
    lines = [
        f"{status.state}  {_params(status.params)}  ({status.id})",
        f"{'STAGE':<{width}}  {'STATE':<11}  {'STARTS':<6}  "
        f"{'FIRST STARTED':<20}  LAST WRITTEN",
    ]
    for s in status.stages:
        lines.append(
            f"{s.name:<{width}}  {s.state:<11}  {s.run_count:<6}  "
            f"{_time(s.first_started):<20}  {_time(s.last_written)}"
        )
    return "\n".join(lines)

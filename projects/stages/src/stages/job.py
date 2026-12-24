"""What a Job declares beyond its Stages."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from stages.stage import Stage


@dataclass(frozen=True)
class Job:
    stage: Stage[Any, None, Any]
    # The longest one Run may last. None: no limit.
    timeout: timedelta | None = None
    # How long a timed-out Run has to clean up before it is killed.
    grace: timedelta = timedelta(seconds=30)

    def __post_init__(self) -> None:
        for name, value in (("timeout", self.timeout), ("grace", self.grace)):
            if value is not None and value <= timedelta(0):
                raise ValueError(f"{name} must be positive")

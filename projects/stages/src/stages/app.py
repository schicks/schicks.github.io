"""Puts Jobs on a backend and gives them a command line."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import ValidationError

from stages.backend import Backend
from stages.runner import Job
from stages.stage import Stage


class App:
    def __init__(
        self, backend: Backend, jobs: Mapping[str, Stage[Any, None, Any]]
    ) -> None:
        self.backend = backend
        # Every Job is checked here, so a badly declared one fails on startup.
        self.jobs = {name: Job(name, stage) for name, stage in jobs.items()}

    def run(self, job: str, params: Any) -> Any:
        return self.jobs[job].run(self.backend, params)

    def main(self, argv: Sequence[str] | None = None) -> None:
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="command", required=True)
        run = commands.add_parser("run", help="run a Job, resuming if it can")
        run.add_argument("job", choices=sorted(self.jobs))
        run.add_argument("--params", default="{}", help="Params as JSON")
        args = parser.parse_args(argv)

        job = self.jobs[args.job]
        try:
            params = job.params.validate_json(args.params)
        except ValidationError as error:
            parser.error(f"bad --params: {error}")

        logging.basicConfig(level=logging.INFO, format="%(message)s")
        job.run(self.backend, params)

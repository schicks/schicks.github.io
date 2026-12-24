"""Puts Jobs on a backend and gives them a command line."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import ValidationError

from stages import status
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

    def status(self, job: str, params: Any = None) -> list[status.InstanceStatus]:
        """What is persisted for every Instance of a Job, or for one Params."""
        chosen = self.jobs[job]
        id = None if params is None else chosen.instance_id(params)
        return status.read(chosen, self.backend, id)

    def main(self, argv: Sequence[str] | None = None) -> None:
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="command", required=True)
        run = commands.add_parser("run", help="run a Job, resuming if it can")
        run.add_argument("job", choices=sorted(self.jobs))
        run.add_argument("--params", default="{}", help="Params as JSON")
        show = commands.add_parser("status", help="show what Runs have persisted")
        show.add_argument("job", choices=sorted(self.jobs))
        show.add_argument("--params", help="show one Instance's Stages")
        args = parser.parse_args(argv)

        job = self.jobs[args.job]
        params = None
        if args.params is not None:
            try:
                params = job.params.validate_json(args.params)
            except ValidationError as error:
                parser.error(f"bad --params: {error}")

        if args.command == "run":
            logging.basicConfig(level=logging.INFO, format="%(message)s")
            job.run(self.backend, params)
            return

        statuses = self.status(args.job, params)
        if not statuses:
            print("no records")
        elif params is None:
            print(status.summary(statuses))
        else:
            print(status.detail(statuses[0]))

"""Puts Jobs on a backend and gives them a command line."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import ValidationError

from stages import status
from stages.backend import Backend
from stages.deadline import EXIT_TIMED_OUT, TimedOut
from stages.job import Job
from stages.runner import LoadedJob
from stages.stage import Stage


def _count(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("cannot be negative")
    return value


class App:
    def __init__(
        self, backend: Backend, jobs: Mapping[str, Stage[Any, None, Any] | Job]
    ) -> None:
        """A bare Stage is a Job with no timeout."""
        self.backend = backend
        # Every Job is checked here, so a badly declared one fails on startup.
        self.jobs = {
            name: LoadedJob(name, job if isinstance(job, Job) else Job(job))
            for name, job in jobs.items()
        }

    def run(self, job: str, params: Any) -> Any:
        return self.jobs[job].run(self.backend, params)

    def status(
        self, job: str, params: Any = None, limit: int | None = None
    ) -> list[status.InstanceStatus]:
        """What is persisted for one Params, or for the Job's Instances.

        With a limit, only that many of the most recently written are read.
        """
        chosen = self.jobs[job]
        if params is not None:
            ids = [chosen.instance_id(params)]
        else:
            ids = status.recent(chosen, self.backend)[:limit]
        return status.read(chosen, self.backend, ids)

    def main(self, argv: Sequence[str] | None = None) -> None:
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="command", required=True)
        run = commands.add_parser("run", help="run a Job, resuming if it can")
        run.add_argument("job", choices=sorted(self.jobs))
        run.add_argument("--params", default="{}", help="Params as JSON")
        show = commands.add_parser("status", help="show what Runs have persisted")
        show.add_argument("job", choices=sorted(self.jobs))
        show.add_argument("--params", help="show one Instance's Stages")
        show.add_argument(
            "--limit",
            type=_count,
            default=20,
            help="how many Instances to list, newest first; 0 for all (default: 20)",
        )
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
            try:
                job.run(self.backend, params)
            except TimedOut as error:
                logging.getLogger("stages").error("%s", error)
                # Threads a Stage left behind must not keep the process alive.
                signal.signal(signal.SIGALRM, signal.SIG_DFL)
                signal.setitimer(signal.ITIMER_REAL, job.grace.total_seconds())
                sys.exit(EXIT_TIMED_OUT)
            return

        if params is not None:
            statuses = self.status(args.job, params)
            print(status.detail(statuses[0]) if statuses else "no records")
            return

        ids = status.recent(job, self.backend)
        shown = ids[: args.limit or None]
        if not shown:
            print("no records")
            return
        print(status.summary(status.read(job, self.backend, shown)))
        if len(shown) < len(ids):
            print(f"{len(shown)} of {len(ids)} Instances; --limit 0 shows all")

"""A small Job. Try: python examples/export.py run export --params '{"day": "2026-01-01"}'

Set CRASH_AFTER=2 to kill it partway through Download, then run it again.
Records go in ./.stages, or wherever STAGES_ROOT says, which may be s3://bucket/prefix.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from stages import After, App, Backend, LocalBackend, Stage


@dataclass(frozen=True)
class Export:
    day: str
    files: int = 4


@dataclass
class Download(Stage[Export, None, list[str]]):
    fetched: list[str] = field(default_factory=list[str])

    def run(self, params: Export, prefix: None) -> list[str]:
        for number in range(len(self.fetched), params.files):
            if os.environ.get("CRASH_AFTER") == str(number):
                os._exit(1)  # as abrupt as a killed container
            print(f"fetching file {number}")
            self.fetched.append(f"{params.day}/{number}")
            self.save()
        return self.fetched


class Count(Stage[Export, list[str], After[list[str], int]]):
    def run(self, params: Export, prefix: list[str]) -> After[list[str], int]:
        return After(prefix, len(prefix))


class Report(Stage[Export, After[list[str], int], str]):
    def run(self, params: Export, prefix: After[list[str], int]) -> str:
        report = f"{prefix.output} files, first {prefix.prefix[0]}"
        print(report)
        return report


def backend() -> Backend:
    root = os.environ.get("STAGES_ROOT", ".stages")
    if not root.startswith("s3://"):
        return LocalBackend(root)
    from stages.s3 import S3Backend

    bucket, _, prefix = root.removeprefix("s3://").partition("/")
    return S3Backend(bucket, prefix)


app = App(
    backend(),
    {"export": Download().then(Count()).then(Report())},
)

if __name__ == "__main__":
    app.main()

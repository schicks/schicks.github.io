from __future__ import annotations

from typing import assert_type

from stage import After, Stage, Step


class Download(Step[None, list[str]]):
    def run(self, prefix: None) -> list[str]:
        return ["a", "b"]


class Parse(Step[After[object, list[str]], int]):
    def run(self, prefix: After[object, list[str]]) -> int:
        return len(prefix.output)


# Needs the latest Output and the one before it.
class Report(Step[After[After[object, list[str]], int], str]):
    def run(self, prefix: After[After[object, list[str]], int]) -> str:
        assert_type(prefix.prefix.output, list[str])
        return f"{prefix.output} of {prefix.prefix.output}"


flat = Download().then(Parse()).then(Report())
ingest = Download().then(Parse())  # a reusable sub-chain is just a value
nested = ingest.then(Report())
right = Download().then(Parse().then(Report()))

print(flat.advance(None).output)
print(nested.advance(None).output)
print(right.advance(None).output)


def rejected() -> None:
    Download().then(Report())  # type: ignore
    Parse().then(Download())  # type: ignore
    bad: Stage[None, After[object, str]] = ingest  # type: ignore
    print(bad)

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from stages import App, LocalBackend, Stage


@dataclass(frozen=True)
class Params:
    day: str


class First(Stage[Params, None, int]):
    def run(self, params: Params, prefix: None) -> int:
        return 1


class Second(Stage[Params, int, None]):
    def run(self, params: Params, prefix: int) -> None:
        if params.day == "bad":
            raise RuntimeError("boom")


class Third(Stage[Params, None, None]): ...


def app(root: Path) -> App:
    return App(LocalBackend(root), {"j": First().then(Second()).then(Third())})


def snapshot(root: Path) -> dict[Path, bytes]:
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_instances_newest_first_with_stage_history(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("good"))
    for _ in range(2):
        with pytest.raises(RuntimeError):
            app(tmp_path).run("j", Params("bad"))
    before = snapshot(tmp_path)

    bad, good = app(tmp_path).status("j")

    assert (bad.state, bad.params) == ("incomplete", {"day": "bad"})
    assert [(s.name, s.state, s.run_count) for s in bad.stages] == [
        ("First", "done", 1),
        ("Second", "incomplete", 2),
        ("Third", "not started", 0),
    ]
    assert good.state == "done"
    first, second = bad.stages[:2]
    assert first.first_started and second.last_written
    assert first.first_started < second.last_written
    assert snapshot(tmp_path) == before, "status must not write"


def test_one_instance_by_params(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("a"))
    app(tmp_path).run("j", Params("b"))
    (only,) = app(tmp_path).status("j", Params("a"))
    assert only.params == {"day": "a"}
    assert app(tmp_path).status("j", Params("never")) == []


def test_records_from_another_shape_are_outdated(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("a"))
    shorter = App(LocalBackend(tmp_path), {"j": First().then(Second())})
    (only,) = shorter.status("j")
    assert only.state == "outdated"
    assert [s.name for s in only.stages] == ["First", "Second", "Third"]


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app(tmp_path).main(["status", "j"])
    assert capsys.readouterr().out == "no records\n"

    app(tmp_path).run("j", Params("a"))
    app(tmp_path).main(["status", "j"])
    out = capsys.readouterr().out
    assert "done        3/3" in out and '{"day":"a"}' in out

    app(tmp_path).main(["status", "j", "--params", '{"day": "a"}'])
    out = capsys.readouterr().out
    assert "Second" in out and "STARTS" in out


class Counting(LocalBackend):
    reads = 0

    def read(self, key: str) -> tuple[bytes, str] | None:
        self.reads += 1
        return super().read(key)


def test_limit_reads_only_the_most_recent(tmp_path: Path) -> None:
    for age, day in enumerate(["newest", "middle", "oldest"]):
        app(tmp_path).run("j", Params(day))
        # Set the times apart outright rather than trusting the clock.
        for path in tmp_path.rglob("*.json"):
            if day.encode() in path.read_bytes():
                os.utime(path, (1_000_000 - age, 1_000_000 - age))
    backend = Counting(tmp_path)
    limited = App(backend, {"j": First().then(Second()).then(Third())})

    found = limited.status("j", limit=2)

    assert sorted(s.params["day"] for s in found) == ["middle", "newest"]
    assert backend.reads == 6  # three Stages of two Instances


def test_cli_limit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for day in "abc":
        app(tmp_path).run("j", Params(day))

    app(tmp_path).main(["status", "j", "--limit", "2"])
    out = capsys.readouterr().out
    assert out.count("done ") == 2 and "2 of 3 Instances" in out

    app(tmp_path).main(["status", "j", "--limit", "0"])
    out = capsys.readouterr().out
    assert out.count("done ") == 3 and "Instances" not in out

    with pytest.raises(SystemExit):
        app(tmp_path).main(["status", "j", "--limit", "-1"])

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from conftest import FakeS3

from stages import After, App, Conflict, FingerprintMismatch, LocalBackend, Stage

EXAMPLE = Path(__file__).parent.parent / "examples" / "export.py"
calls: list[str] = []


@dataclass(frozen=True)
class Params:
    day: str


class First(Stage[Params, None, int]):
    def run(self, params: Params, prefix: None) -> int:
        calls.append("First")
        return 1


class Second(Stage[Params, int, After[int, str]]):
    def run(self, params: Params, prefix: int) -> After[int, str]:
        calls.append("Second")
        if params.day == "crash" and calls.count("Second") == 1:
            raise RuntimeError("boom")
        return After(prefix, "two")


class Last(Stage[Params, After[int, str], str]):
    def run(self, params: Params, prefix: After[int, str]) -> str:
        calls.append("Last")
        return f"{prefix.prefix} {prefix.output}"


class Noop(Stage[Params, str, None]): ...


class NoRun(Stage[Params, None, int]): ...


@dataclass
class Resumable(Stage[Params, None, int]):
    seen: list[int] = field(default_factory=list[int])

    def run(self, params: Params, prefix: None) -> int:
        calls.append(f"seen {self.seen}")
        self.seen.append(len(self.seen))
        self.save()
        if len(self.seen) < 3:
            raise RuntimeError("boom")
        return sum(self.seen)


class Overtaken(Stage[Params, None, None]):
    """While it runs, a second Run of the same Instance finishes."""

    def run(self, params: Params, prefix: None) -> None:
        calls.append("Overtaken")
        if len(calls) == 1:
            App(LocalBackend(params.day), {"j": Overtaken()}).run("j", params)


@pytest.fixture(autouse=True)
def clear_calls() -> None:
    calls.clear()


def app(root: Path) -> App:
    return App(LocalBackend(root), {"j": First().then(Second()).then(Last())})


def test_done_stages_are_not_run_again(tmp_path: Path) -> None:
    assert app(tmp_path).run("j", Params("a")) == "1 two"
    assert app(tmp_path).run("j", Params("a")) == "1 two"
    assert calls == ["First", "Second", "Last"]


def test_each_params_is_its_own_instance(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("a"))
    app(tmp_path).run("j", Params("b"))
    assert calls.count("First") == 2


def test_resumes_after_the_last_done_stage(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError):
        app(tmp_path).run("j", Params("crash"))
    assert app(tmp_path).run("j", Params("crash")) == "1 two"
    assert calls == ["First", "Second", "Second", "Last"]


def test_a_carried_prefix_is_not_stored_again(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("a"))
    (record,) = tmp_path.glob("j/*/Second.json")
    assert b'"output":"two"' in record.read_bytes()


def test_progress_is_restored(tmp_path: Path) -> None:
    job = App(LocalBackend(tmp_path), {"j": Resumable()})
    for _ in range(2):
        with pytest.raises(RuntimeError):
            job.run("j", Params("a"))
    assert job.run("j", Params("a")) == 3
    assert calls == ["seen []", "seen [0]", "seen [0, 1]"]


def test_changed_chain_fails_before_running_anything(tmp_path: Path) -> None:
    app(tmp_path).run("j", Params("a"))
    calls.clear()
    longer = First().then(Second()).then(Last()).then(Noop())
    with pytest.raises(FingerprintMismatch):
        App(LocalBackend(tmp_path), {"j": longer}).run("j", Params("a"))
    assert calls == []


def test_an_overtaken_run_cannot_write(tmp_path: Path) -> None:
    job = App(LocalBackend(tmp_path), {"j": Overtaken()})
    with pytest.raises(Conflict):
        job.run("j", Params(str(tmp_path)))


def test_bad_declarations_fail_on_startup(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="several Stages"):
        App(LocalBackend(tmp_path), {"j": First().then(Second()).then(Last()).then(Noop()).then(Noop())})  # type: ignore
    with pytest.raises(TypeError, match="no run"):
        App(LocalBackend(tmp_path), {"j": NoRun()})


@pytest.mark.parametrize("where", ["local", "s3"])
def test_cli_resumes_a_killed_process(
    where: str, request: pytest.FixtureRequest, tmp_path: Path
) -> None:
    root, extra = str(tmp_path), dict[str, str]()
    if where == "s3":
        fake: FakeS3 = request.getfixturevalue("s3")
        root, extra = f"s3://{fake.bucket}/runs", fake.env

    def run(**env: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(EXAMPLE), "run", "export"]
        command += ["--params", '{"day": "d"}']
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            env={**os.environ, **extra, "STAGES_ROOT": root, **env},
        )

    killed = run(CRASH_AFTER="2")
    assert killed.returncode == 1
    resumed = run()
    assert resumed.returncode == 0, resumed.stderr
    assert "4 files, first d/0" in resumed.stdout
    assert "Download: running (run count 2)" in resumed.stderr
    assert "Download: done" in resumed.stderr
    assert "Download: already done" in run().stderr

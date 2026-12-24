from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import pytest

from stages import App, Job, LocalBackend, Stage, TimedOut

cleaned: list[str] = []


@dataclass(frozen=True)
class Params:
    seconds: float


class Sleep(Stage[Params, None, None]):
    def run(self, params: Params, prefix: None) -> None:
        try:
            time.sleep(params.seconds)
        except Exception:
            cleaned.append("swallowed")
        finally:
            cleaned.append("finally")


class Fail(Stage[Params, None, None]):
    def run(self, params: Params, prefix: None) -> None:
        raise RuntimeError("boom")


def short(stage: Stage[Params, None, None], root: Path) -> App:
    job = Job(stage, timedelta(seconds=0.2), grace=timedelta(seconds=0.2))
    return App(LocalBackend(root), {"j": job})


def test_a_slow_run_is_stopped_and_cleans_up(tmp_path: Path) -> None:
    cleaned.clear()
    started = time.monotonic()
    with pytest.raises(TimedOut):
        short(Sleep(), tmp_path).run("j", Params(10))
    assert time.monotonic() - started < 5
    assert cleaned == ["finally"]


def test_a_quick_run_leaves_no_alarm_behind(tmp_path: Path) -> None:
    short(Sleep(), tmp_path).run("j", Params(0))
    time.sleep(0.5)


def test_quiet_past_the_timeout_is_dead(tmp_path: Path) -> None:
    app = short(Fail(), tmp_path)
    with pytest.raises(RuntimeError):
        app.run("j", Params(0))
    (fresh,) = app.status("j")
    time.sleep(0.5)
    (old,) = app.status("j")

    assert (fresh.state, fresh.stages[0].state) == ("incomplete", "incomplete")
    assert (old.state, old.stages[0].state) == ("dead", "dead")

    unlimited = App(LocalBackend(tmp_path), {"j": Fail()})
    assert unlimited.status("j")[0].state == "incomplete"


def test_timeouts_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Job(Sleep(), timedelta(0))


SCRIPT = """
import sys, threading, time
from dataclasses import dataclass
from datetime import timedelta
from stages import App, Job, LocalBackend, Stage

@dataclass(frozen=True)
class Params:
    mode: str = "sleep"

class Slow(Stage[Params, None, None]):
    def run(self, params: Params, prefix: None) -> None:
        if params.mode == "thread":
            threading.Thread(target=time.sleep, args=(30,)).start()
        try:
            time.sleep(30)
        except BaseException:
            if params.mode == "stubborn":
                time.sleep(30)
            raise

job = Job(Slow(), timedelta(seconds=0.2), grace=timedelta(seconds=0.2))
App(LocalBackend(sys.argv[1]), {"j": job}).main(sys.argv[2:])
"""


@pytest.mark.parametrize("mode", ["sleep", "stubborn", "thread"])
def test_the_cli_process_always_ends(mode: str, tmp_path: Path) -> None:
    script = tmp_path / "job.py"
    script.write_text(SCRIPT)
    params = f'{{"mode": "{mode}"}}'
    command = [sys.executable, str(script), str(tmp_path), "run", "j"]
    ended = subprocess.run(
        [*command, "--params", params], capture_output=True, text=True, timeout=10
    )

    # One that will not stop is killed before the CLI can report it.
    expected = "killing the process" if mode == "stubborn" else "timed out"
    assert expected in ended.stderr
    # A thread left behind is ended by the signal itself.
    assert ended.returncode == (-14 if mode == "thread" else 124), ended.stderr

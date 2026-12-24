"""Stops a Run that has gone on too long. Uses SIGALRM, so Unix only."""

from __future__ import annotations

import logging
import os
import signal
import threading
from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
from types import FrameType

log = logging.getLogger("stages")

# What coreutils `timeout` exits with.
EXIT_TIMED_OUT = 124


class TimedOut(BaseException):
    """The Run reached its timeout.

    Not an Exception, so that a Stage's `except Exception` does not swallow it.
    """


@contextmanager
def deadline(timeout: timedelta | None, grace: timedelta) -> Generator[None]:
    """Raise TimedOut in the block after `timeout`, and end the process if the
    block is still running `grace` after that.
    """
    if timeout is None:
        yield
        return
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("a Job with a timeout must run on the main thread")

    expired = False

    def alarm(signum: int, frame: FrameType | None) -> None:
        nonlocal expired
        if expired:
            log.error("still running after the grace period; killing the process")
            os._exit(EXIT_TIMED_OUT)
        expired = True
        signal.setitimer(signal.ITIMER_REAL, grace.total_seconds())
        raise TimedOut(f"timed out after {timeout}")

    previous = signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, timeout.total_seconds())
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
